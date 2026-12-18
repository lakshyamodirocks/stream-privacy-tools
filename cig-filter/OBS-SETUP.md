# OBS + filter (made 17 Dec 2026)
1. Double-click F:\Projects\cig-filter\start_filter.bat  -> two windows: "Stream Camera" (for OBS) and "My Preview" (mirror, for you). Wait 3 s for the first picture.
2. Open OBS. Scene collection "CigFilter" is selected (Scene Collection menu if not). Scene "Stream" = window capture of "Stream Camera".
3. Mic/Aux and Desktop Audio have a +3000 ms sync offset, so the voice lines up with the delayed picture.
4. Keep "Stream Camera" open (not minimized) while streaming or recording. P = privacy card, Q = quit.
5. First: Start Recording (private, goes to your Videos folder), then we check that file the same way as the tests.
Rollback: user.ini.bak-cigfilter-1217 in %APPDATA%\obs-studio; Untitled.json is untouched.
