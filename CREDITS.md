# Credits and distribution notes

The MIT license in this directory covers the original contributions to this Python edition. Third-party software, data and assets retain their own licensing terms.

The behavior and visual reference is **DynamicIsland 1.28.0** by **mihailkotovski**, distributed as a Windows WPF application. This project is an independent Python port with English localization. Credit for the original interaction design belongs to the upstream project. [Original project](https://github.com/mihailkotovski/DynamicIsland)

The two supplied source archives contain no project-wide LICENSE, COPYING file, or code-license grant in their README or project file. Their availability alone does not establish redistribution terms for the original source. This project uses newly authored Python code and system typography. The upstream binary, XAML, C#, screenshots, SF Pro fonts, SF Symbols outlines and rendered device sprites are excluded from Git.

The upstream font notes identify Apple’s separate terms. The upstream README credits the AirPods and AirPods Max models to polyman, and the JBL Charge 3 model to Aleksei Rozumnyi, under CC BY 4.0. The optional private build uses the original 81-frame sheets from the 1.28.0 archive unchanged. These renders are outside the Python MIT license. Do not distribute builds containing them without verifying permission.
Model sources: [AirPods, case removed](https://sketchfab.com/3d-models/airpods-3e-generation-ed331e742ab944e683dcddd59ab0713e), [AirPods Max, recolored silver](https://sketchfab.com/3d-models/airpods-max-sky-blue-3d0643db08fc4ef89bda55a74077ece4), [JBL Charge 3](https://sketchfab.com/3d-models/jbl-charge-3-speaker-661f85fe3e4048f59785b2a75ffa52f8).
For private local pairing animations and device status icons run `python import_gadgets.py "path/to/DynamicIsland-1.28.0.zip"` before launching or building. With the original sheets, the popup plays the 1.28.0 turn, drop, sway and low-battery shake. Without them the status row uses a Bluetooth glyph and the popup uses static Python artwork. [Apple fonts](https://developer.apple.com/fonts/) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

Local city suggestions use GeoNames via geonamescache. The Python port indexes the city names and supplies selected English exonyms. Online geocoding and forecasts use Open-Meteo. Location data © GeoNames, CC BY 4.0. Weather data via Open-Meteo, CC BY 4.0. The free hosted endpoint is for noncommercial use. [GeoNames](https://www.geonames.org/) · [Open-Meteo](https://open-meteo.com/en/terms) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

Qt for Python provides the UI under its applicable Qt/PySide licensing terms. Qt libraries remain dynamically linked. The dependency list and build script identify the components used by the packaged application. Each dependency retains its own notices and license. [Qt licensing](https://www.qt.io/licensing/open-source-lgpl-obligations)

Lyrics and media artwork belong to their respective rights holders. The port displays metadata from the current Windows session and requests synchronized lines from six lyric services in parallel. No sample songs or recordings are included.


## Main menu icons

[Lucide](https://github.com/lucide-icons/lucide) — hourglass, pause, play, volume-2, volume-x, sun, layers, cloud-sun, scan-line, sliders-horizontal, paintbrush, log-out.

ISC License

Copyright (c) 2026 Lucide Icons and Contributors

Permission to use, copy, modify, and/or distribute this software for any
purpose with or without fee is hereby granted, provided that the above
copyright notice and this permission notice appear in all copies.

THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES
WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF
MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR
ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES
WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN
ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF
OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.

---

The following Lucide icons are derived from the Feather project:

airplay, alert-circle, alert-octagon, alert-triangle, aperture, arrow-down-circle, arrow-down-left, arrow-down-right, arrow-down, arrow-left-circle, arrow-left, arrow-right-circle, arrow-right, arrow-up-circle, arrow-up-left, arrow-up-right, arrow-up, at-sign, calendar, cast, check, chevron-down, chevron-left, chevron-right, chevron-up, chevrons-down, chevrons-left, chevrons-right, chevrons-up, circle, clipboard, clock, code, columns, command, compass, corner-down-left, corner-down-right, corner-left-down, corner-left-up, corner-right-down, corner-right-up, corner-up-left, corner-up-right, crosshair, database, divide-circle, divide-square, dollar-sign, download, external-link, feather, frown, hash, headphones, help-circle, info, italic, key, layout, life-buoy, link-2, link, loader, lock, log-in, log-out, maximize, meh, minimize, minimize-2, minus-circle, minus-square, minus, monitor, moon, more-horizontal, more-vertical, move, music, navigation-2, navigation, octagon, pause-circle, percent, plus-circle, plus-square, plus, power, radio, rss, search, server, share, shopping-bag, sidebar, smartphone, smile, square, table-2, tablet, target, terminal, trash-2, trash, triangle, tv, type, upload, x-circle, x-octagon, x-square, x, zoom-in, zoom-out

The MIT License (MIT) (for the icons listed above)

Copyright (c) 2013-present Cole Bemis

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
