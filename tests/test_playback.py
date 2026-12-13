"""Local timing and provider fixtures. Never contacts a music service."""

import asyncio
import unittest
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, Mock, patch

from island import lyrics, windows
from island.playback import PlaybackClock


class PlaybackTests(unittest.TestCase):
    def test_rate_seek_pause_buffer_resume_and_stale(self):
        clock = PlaybackClock()
        song = ("player", "song", "artist")
        clock.report(song, 0, 0, 10, True, 1.5, False)
        self.assertAlmostEqual(clock.position(2), 13)
        clock.report(song, 2, 2, 13.1, True, 1.5, False)
        self.assertEqual(clock.position(2), 13)
        self.assertAlmostEqual(clock.position(2.35), 13.625)
        clock.report(song, 3, 3, 16, False, 1., False)
        self.assertEqual(clock.position(12), 16)
        clock.report(song, 12, 4, 16, True, 1., False)
        clock.report(song, 13, 5, 17, True, 1., True)
        self.assertEqual(clock.position(20), 17)
        clock.report(song, 20, 6, 17, True, 1., False)
        clock.seek(94, 21)
        self.assertFalse(clock.report(song, 20.9, 7, 18, True, 1., False))
        self.assertFalse(clock.report(song, 22, 5, 15, True, 1., False))
        self.assertEqual(clock.position(22), 95)
        clock.report(song, 22, 8, 95.16, True, 1., False)
        self.assertEqual(clock.position(22), 95.16)
        clock.report(song, 100, 9, 100, True, 1., False, force=True)
        self.assertEqual(clock.position(100), 100)
        clock.report(("player", "new", "artist"), 101, 1, 0, True, 1., False)
        self.assertAlmostEqual(clock.position(102), 1)

    def test_offset_and_match_filter(self):
        self.assertEqual(lyrics.parse_lrc("[offset:+200]\n[00:01]first"), [(.8, "first")])
        self.assertEqual(lyrics.parse_lrc("[00:01]first\n[offset:-250]"), [(1.25, "first")])
        row = {"trackName": "Test-song", "artistName": "Artist", "duration": 180}
        rows = [
            {**row, "artistName": "Other", "syncedLyrics": "[00:01]wrong artist"},
            {**row, "duration": 183.01, "syncedLyrics": "[00:01]wrong length"},
            {**row, "trackName": "Different", "syncedLyrics": "[00:01]wrong title"},
            {**row, "plainLyrics": "plain"},
            {**row, "duration": 177, "syncedLyrics": "[00:01]correct"},
        ]
        with patch.object(lyrics, "ask", return_value=rows):
            self.assertEqual(lyrics.lookup("LRCLIB", "Test Song", "Artist", 180), "[00:01]correct")

    def test_provider_fallback_and_cache(self):
        self.addCleanup(lyrics.lyrics.cache_clear)
        from threading import Barrier, Event

        started = Barrier(6, timeout=2)
        release = Event()

        def provider(source, *_):
            started.wait()
            if source == "LRCLIB":
                release.wait(2)
                return "[00:01]late"
            if source == "Deezer":
                raise OSError
            return {"NetEase": "plain", "Paxsenix": "[00:01]synced"}.get(source, "")

        args = ("Test Song", "Artist", 180.)
        with patch.object(lyrics, "lookup", side_effect=provider) as lookup:
            try:
                self.assertEqual(lyrics.lyrics(*args), ([(1., "synced")], ""))
                lyrics.lyrics(*args)
                self.assertEqual({c.args[0] for c in lookup.call_args_list}, set(lyrics.SOURCES))
                self.assertEqual(lookup.call_count, 6)
            finally:
                release.set()

    def test_plain_after_provider_deadline(self):
        from threading import Event

        release = Event()
        self.addCleanup(lyrics.lyrics.cache_clear)

        def provider(source, *_):
            if source == "LRCLIB":
                return "plain"
            release.wait(2)
            return "[00:01]late"

        with patch.object(lyrics, "lookup", side_effect=provider), patch.object(lyrics, "LOOKUP_TIMEOUT", .15):
            try:
                self.assertEqual(lyrics.lyrics("Deadline", "Artist", 180.), ([], "plain"))
            finally:
                release.set()

    def test_windows_reports_rate_and_buffering(self):
        from winrt.windows.media import control

        manager = Mock()
        player = Mock(source_app_user_model_id="fixture")
        manager.get_sessions.return_value = [player]
        manager.get_current_session.return_value = player
        player.try_get_media_properties_async = AsyncMock(
            return_value=Mock(title="Test", artist="Artist", album_title="Album", thumbnail=None)
        )
        player.get_playback_info.return_value = Mock(playback_status=4, playback_rate=1.5)
        now = datetime.now(UTC)
        player.get_timeline_properties.return_value = Mock(
            position=timedelta(seconds=10), end_time=timedelta(seconds=180),
            last_updated_time=now - timedelta(seconds=2),
        )
        service = windows.Media()
        self.addCleanup(service.close)
        with patch.object(control, "GlobalSystemMediaTransportControlsSessionManager") as api, \
                patch.object(windows, "datetime") as wall:
            wall.now.return_value = now
            api.request_async = AsyncMock(return_value=manager)
            data = asyncio.run(service.run())
            self.assertEqual(data["position"], 13)
            self.assertTrue(data["playing"])
            player.get_playback_info.return_value.playback_status = 2
            data = asyncio.run(service.run())
            self.assertTrue(data["buffering"])
            self.assertFalse(data["playing"])
            self.assertEqual(data["position"], 10)

    def test_listener_lifetime(self):
        service = windows.Media()
        player = Mock(source_app_user_model_id="player")
        service._watch(player)
        service._watch(player)
        player.add_playback_info_changed.assert_called_once()
        player.add_timeline_properties_changed.call_args.args[0](player, None)
        self.assertTrue(service.changed.is_set())
        service.close()
        service.close()
        player.remove_timeline_properties_changed.assert_called_once()
        player.remove_playback_info_changed.assert_called_once()
        player.remove_media_properties_changed.assert_called_once()
