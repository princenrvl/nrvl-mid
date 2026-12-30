# Privacy

NRVL MID converts your files on your computer. It does not upload files or personal data, and it has no analytics.

The app's own network use is limited to two things.

First, the update check: at launch the app asks github.com whether a newer release exists,
and downloads it only when you choose "Update now". GitHub sees your IP address, as for any web request
(see the GitHub Privacy Statement). To turn the check off, open About and clear "Check at launch".

Second, the speech model. The first time you convert audio or video, the app asks before downloading it
(about 150 MB) from huggingface.co, which sees your IP address. Your audio stays on your computer.

Text in pictures is read with the OCR built into macOS or Windows.

On Windows the window is drawn by Microsoft Edge WebView2, which may send its own diagnostic data to Microsoft
(see the Microsoft Privacy Statement).

Telemetry in the bundled ONNX Runtime is turned off by the app.
