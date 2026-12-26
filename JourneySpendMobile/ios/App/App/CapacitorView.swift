import SwiftUI
import Capacitor
import WebKit
import UIKit

/// Native WKWebView download handling for JourneySpend spreadsheet exports.
final class JourneySpendBridgeViewController: CAPBridgeViewController, WKDownloadDelegate, WKNavigationDelegate {

    private var completedDownloadURL: URL?

    /// Capacitor's documented subclass hook. Set this controller as the WebView
    /// navigation delegate so the WKDownload callbacks below can be received.
    override func capacitorDidLoad() {
        super.capacitorDidLoad()
        bridge?.webView?.navigationDelegate = self
    }

    func webView(_ webView: WKWebView,
                 decidePolicyFor navigationResponse: WKNavigationResponse,
                 decisionHandler: @escaping (WKNavigationResponsePolicy) -> Void) {
        guard let mimeType = navigationResponse.response.mimeType?.lowercased(),
              isSpreadsheetMimeType(mimeType) else {
            decisionHandler(.allow)
            return
        }
        decisionHandler(.download)
    }

    func webView(_ webView: WKWebView,
                 navigationResponse: WKNavigationResponse,
                 didBecome download: WKDownload) {
        download.delegate = self
    }

    func download(_ download: WKDownload,
                  decideDestinationUsing response: URLResponse,
                  suggestedFilename: String,
                  completionHandler: @escaping (URL?) -> Void) {
        let safeName = suggestedFilename.isEmpty
            ? "JourneySpend_Prospective_Targets.xls"
            : URL(fileURLWithPath: suggestedFilename).lastPathComponent
        let destination = FileManager.default.temporaryDirectory
            .appendingPathComponent("JourneySpend-" + safeName)
        try? FileManager.default.removeItem(at: destination)
        completedDownloadURL = destination
        completionHandler(destination)
    }

    func downloadDidFinish(_ download: WKDownload) {
        guard let fileURL = completedDownloadURL,
              FileManager.default.fileExists(atPath: fileURL.path) else { return }

        DispatchQueue.main.async { [weak self] in
            guard let self = self else { return }
            let activity = UIActivityViewController(
                activityItems: [fileURL],
                applicationActivities: nil
            )
            if let popover = activity.popoverPresentationController {
                popover.sourceView = self.view
                popover.sourceRect = CGRect(
                    x: self.view.bounds.midX,
                    y: self.view.bounds.maxY - 40,
                    width: 1,
                    height: 1
                )
                popover.permittedArrowDirections = []
            }
            self.present(activity, animated: true)
        }
    }

    func download(_ download: WKDownload,
                 didFailWithError error: Error,
                 resumeData: Data?) {
        DispatchQueue.main.async { [weak self] in
            guard let self = self else { return }
            let alert = UIAlertController(
                title: "Spreadsheet download failed",
                message: error.localizedDescription,
                preferredStyle: .alert
            )
            alert.addAction(UIAlertAction(title: "OK", style: .default))
            self.present(alert, animated: true)
        }
    }

    private func isSpreadsheetMimeType(_ mimeType: String) -> Bool {
        mimeType.contains("spreadsheet") ||
        mimeType.contains("excel") ||
        mimeType.contains("ms-excel") ||
        mimeType.contains("csv") ||
        mimeType.contains("octet-stream")
    }
}

public struct CapacitorView: UIViewControllerRepresentable {
    public func makeUIViewController(context: Context) -> CAPBridgeViewController {
        JourneySpendBridgeViewController()
    }

    public func updateUIViewController(_ vc: CAPBridgeViewController, context: Context) {}
}
