# JourneySpend — native iOS spreadsheet download

This version handles spreadsheet responses at the native `WKWebView` download
layer. It no longer depends on JavaScript detecting Streamlit's temporary
anchors, blob URLs, or registering Capacitor plugins on a remote page.

When WebKit receives an XLS/XLSX/CSV response, it converts the response to a
native download, stores the file in the app's temporary directory, and presents
the iOS share sheet. Dismissing the sheet should return to JourneySpend.

## Apply and sync

From the project root (`JourneySpendMobile`):

```bash
npm install
npx cap sync ios
npx cap open ios
```

Build and run on the iPhone from Xcode. The native handler is in
`ios/App/App/CapacitorView.swift`.

## Test

1. Keep Streamlit running on the Mac and use its reachable LAN address in
   `capacitor.config.json` for local testing.
2. Open JourneySpend in the iOS app and choose Prospective Targets.
3. Tap the XLS download button. iOS should show its share sheet for the file.
4. Choose Save to Files or another destination, then dismiss the share sheet.
   JourneySpend should remain available underneath.

## Notes

- This native response handler depends on WebKit delivering the export with an
  Excel, spreadsheet, CSV, or generic binary MIME type.
- The iOS app is a WebView client of Streamlit; the Mac-hosted Streamlit server
  must be running and reachable on the same network for local testing.
- Public distribution should use HTTPS hosting, not a private LAN address.
- Source updated here; physical-device/Xcode build testing is not available in
  this environment. If the response still displays inline, share the download
  URL or server response headers so its MIME/disposition can be matched.
