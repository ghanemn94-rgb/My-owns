// يجرب الرفع في محرك سفاري على الماك: swiftc tools/webkit_upload.swift -o /tmp/wk && /tmp/wk http://localhost:9001/m/ID FILE [SECONDS]
// يختار الملف مثل المستخدم، ويطبع رسالة الصفحة كل ما تغيرت. ما يجرب قفل الآيفون ولا ذاكرته.
import AppKit
import WebKit

final class T: NSObject, WKUIDelegate, WKNavigationDelegate {
    let w = WKWebView(frame: NSRect(x: 0, y: 0, width: 390, height: 844), configuration: WKWebViewConfiguration())
    let url = URL(string: CommandLine.arguments[1])!, file = URL(fileURLWithPath: CommandLine.arguments[2])
    let most = CommandLine.arguments.count > 3 ? Double(CommandLine.arguments[3])! : 900
    let t0 = Date()
    var picked = false, last = "", printed = Date.distantPast
    func say(_ s: String) { print(String(format: "%.0fs ", Date().timeIntervalSince(t0)) + s); fflush(stdout) }
    func go() {
        // النافذة مخفية، والصفحة لازم تحسب نفسها قدام المستخدم
        w.configuration.userContentController.addUserScript(WKUserScript(source: "Object.defineProperty(document, 'hidden', { get: () => false })", injectionTime: .atDocumentStart, forMainFrameOnly: true))
        w.uiDelegate = self; w.navigationDelegate = self
        w.load(URLRequest(url: url))
        Timer.scheduledTimer(withTimeInterval: 1, repeats: true) { _ in self.look() }
    }
    func look() {
        if Date().timeIntervalSince(t0) > most { say("TIMEOUT"); exit(2) }
        w.evaluateJavaScript("[document.getElementById('msg')?.textContent ?? 'PAGE-GONE', document.getElementById('cut')?.hidden === false ? 'choose' : ''].join('|')") { v, _ in
            guard let m = v as? String else { return }
            if self.picked && m.hasPrefix("PAGE-GONE") { self.say("DONE"); exit(0) }
            if m.hasSuffix("|choose") { self.w.evaluateJavaScript("document.querySelector('input[name=len][value=\"0\"]').click(); document.getElementById('send').click()") }
            if m != self.last && Date().timeIntervalSince(self.printed) > 8 { self.say(m); self.last = m; self.printed = Date() }
        }
    }
    func webView(_ v: WKWebView, didFinish n: WKNavigation!) {
        if !picked { v.evaluateJavaScript("document.getElementById('file')?.click()") }
    }
    func webView(_ v: WKWebView, didFailProvisionalNavigation n: WKNavigation!, withError e: Error) {
        say("load: \(e.localizedDescription)")
        DispatchQueue.main.asyncAfter(deadline: .now() + 2) { v.load(URLRequest(url: self.url)) }
    }
    func webViewWebContentProcessDidTerminate(_ v: WKWebView) { say("WEB PROCESS CRASHED"); exit(3) }
    func webView(_ v: WKWebView, runOpenPanelWith p: WKOpenPanelParameters, initiatedByFrame f: WKFrameInfo, completionHandler h: @escaping ([URL]?) -> Void) {
        picked = true; say("file picked"); h([file])
    }
    func webView(_ v: WKWebView, runJavaScriptConfirmPanelWithMessage m: String, initiatedByFrame f: WKFrameInfo, completionHandler h: @escaping (Bool) -> Void) { say("confirm: " + m); h(true) }
}
let app = NSApplication.shared
app.setActivationPolicy(.prohibited)
let t = T()
t.go()
app.run()
