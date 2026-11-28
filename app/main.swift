// macclean.app — a small native window around the macclean engine.
//
// Starts `/usr/bin/python3 Resources/engine/macclean.py --ready-line --parent-pid <us>`,
// waits for the line "MACCLEAN_URL <url>", and shows that page in a WebKit view.
// Only the engine's own 127.0.0.1 address may load in the window. Quitting the app
// stops the engine (SIGTERM, then SIGKILL after 3 s); the engine also stops by itself
// if this app crashes, because it watches our process id.

import Cocoa
import WebKit

private let pythonHint = """
macclean needs Python 3, which comes with Apple's free Command Line Tools.
Open Terminal, run:  xcode-select --install
then open macclean again.
"""

final class AppDelegate: NSObject, NSApplicationDelegate, NSWindowDelegate,
                         WKNavigationDelegate, WKScriptMessageHandler {
    private var window: NSWindow!
    private var webView: WKWebView!
    private var engine: Process?
    private var origin = ""            // "http://127.0.0.1:<port>" once the engine is ready
    private var started = false
    private var quitting = false
    private var outputBuffer = Data()
    private var stderrText = ""

    // MARK: launch

    func applicationDidFinishLaunching(_ notification: Notification) {
        buildMenu()

        let config = WKWebViewConfiguration()
        config.userContentController.add(self, name: "copy")
        webView = WKWebView(frame: .zero, configuration: config)
        webView.navigationDelegate = self

        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1280, height: 860),
                          styleMask: [.titled, .closable, .miniaturizable, .resizable],
                          backing: .buffered, defer: false)
        window.title = "macclean"
        window.minSize = NSSize(width: 980, height: 640)
        window.contentView = webView
        window.delegate = self
        window.center()
        window.setFrameAutosaveName("maccleanMainWindow")
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)

        showMessage("Starting macclean…", detail: "")
        startEngine()
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }

    func applicationWillTerminate(_ notification: Notification) {
        quitting = true
        stopEngine()
    }

    // MARK: engine

    private func startEngine() {
        guard let resources = Bundle.main.resourceURL else {
            showMessage("macclean's files are missing from the app.", detail: "Rebuild it with ./build-app.sh")
            return
        }
        let engineDir = resources.appendingPathComponent("engine", isDirectory: true)
        let script = engineDir.appendingPathComponent("macclean.py")

        let p = Process()
        p.executableURL = URL(fileURLWithPath: "/usr/bin/python3")
        // Arguments are passed as a list, so paths with spaces are safe.
        p.arguments = ["-B", "-s", script.path, "--no-open", "--ready-line",
                       "--parent-pid", String(ProcessInfo.processInfo.processIdentifier)]
        var env = ProcessInfo.processInfo.environment
        env["MACCLEAN_APP"] = "1"
        env["PYTHONDONTWRITEBYTECODE"] = "1"   // never write inside the signed app
        p.environment = env
        p.currentDirectoryURL = engineDir

        let out = Pipe()
        let err = Pipe()
        p.standardOutput = out
        p.standardError = err

        out.fileHandleForReading.readabilityHandler = { [weak self] handle in
            let data = handle.availableData
            if data.isEmpty { handle.readabilityHandler = nil; return }
            Task { @MainActor [weak self] in self?.gotOutput(data) }
        }
        err.fileHandleForReading.readabilityHandler = { [weak self] handle in
            let data = handle.availableData
            if data.isEmpty { handle.readabilityHandler = nil; return }
            let text = String(decoding: data, as: UTF8.self)
            Task { @MainActor [weak self] in self?.appendStderr(text) }
        }
        p.terminationHandler = { [weak self] proc in
            let status = proc.terminationStatus
            Task { @MainActor [weak self] in self?.engineExited(status) }
        }

        do {
            try p.run()
        } catch {
            showMessage("Couldn't start macclean's engine.", detail: "\(error.localizedDescription)\n\n\(pythonHint)")
            return
        }
        engine = p

        perform(#selector(engineTimedOut), with: nil, afterDelay: 15)
    }

    @objc private func engineTimedOut() {
        guard !started, !quitting else { return }
        showMessage("macclean's engine didn't start within 15 seconds.",
                    detail: stderrText.isEmpty ? pythonHint : stderrText)
    }

    private func cancelTimeout() {
        NSObject.cancelPreviousPerformRequests(withTarget: self, selector: #selector(engineTimedOut), object: nil)
    }

    private func gotOutput(_ data: Data) {
        if started { return }
        outputBuffer.append(data)
        // The ready line may arrive in pieces: only act on complete lines.
        while let newline = outputBuffer.firstIndex(of: 0x0A) {
            let lineData = outputBuffer.subdata(in: outputBuffer.startIndex..<newline)
            outputBuffer.removeSubrange(outputBuffer.startIndex...newline)
            let line = String(decoding: lineData, as: UTF8.self)
                .trimmingCharacters(in: .whitespacesAndNewlines)
            let prefix = "MACCLEAN_URL "
            guard line.hasPrefix(prefix),
                  let url = URL(string: String(line.dropFirst(prefix.count))),
                  url.scheme == "http", url.host == "127.0.0.1", let port = url.port else { continue }
            started = true
            cancelTimeout()
            origin = "http://127.0.0.1:\(port)"
            webView.load(URLRequest(url: url))
            return
        }
    }

    private func appendStderr(_ text: String) {
        stderrText += text
        if stderrText.count > 4000 { stderrText = String(stderrText.suffix(4000)) }
    }

    private func engineExited(_ status: Int32) {
        engine = nil
        if quitting { return }
        cancelTimeout()
        if !started {
            showMessage("macclean's engine stopped before it was ready (exit code \(status)).",
                        detail: stderrText.isEmpty ? pythonHint : stderrText)
        } else {
            showMessage("macclean's engine stopped unexpectedly.",
                        detail: stderrText.isEmpty ? "Quit macclean and open it again." : stderrText)
        }
        started = false
        origin = ""
    }

    private func stopEngine() {
        guard let p = engine, p.isRunning else { return }
        p.terminate()                                    // SIGTERM
        let deadline = Date().addingTimeInterval(3)
        while p.isRunning && Date() < deadline { usleep(50_000) }
        if p.isRunning { kill(p.processIdentifier, SIGKILL) }
    }

    // MARK: web view

    func webView(_ webView: WKWebView,
                 decidePolicyFor navigationAction: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let url = navigationAction.request.url else { decisionHandler(.cancel); return }
        if url.scheme == "about" { decisionHandler(.allow); return }   // our own status messages
        if !origin.isEmpty, url.scheme == "http", url.host == "127.0.0.1",
           let port = url.port, "http://127.0.0.1:\(port)" == origin {
            decisionHandler(.allow)
            return
        }
        decisionHandler(.cancel)   // nothing else may load in this window
    }

    // "Copy" buttons in the page post here; the web clipboard API isn't dependable in app windows.
    func userContentController(_ userContentController: WKUserContentController,
                               didReceive message: WKScriptMessage) {
        guard message.name == "copy", let text = message.body as? String,
              message.frameInfo.request.url?.host == "127.0.0.1" else { return }
        NSPasteboard.general.clearContents()
        NSPasteboard.general.setString(text, forType: .string)
    }

    // MARK: window & menus

    func windowWillClose(_ notification: Notification) {
        NSApp.terminate(nil)
    }

    @objc private func reloadPage(_ sender: Any?) {
        if started { webView.reload() }
    }

    private func buildMenu() {
        let main = NSMenu()

        let appItem = NSMenuItem()
        main.addItem(appItem)
        let appMenu = NSMenu()
        appMenu.addItem(withTitle: "About macclean",
                        action: #selector(NSApplication.orderFrontStandardAboutPanel(_:)), keyEquivalent: "")
        appMenu.addItem(.separator())
        appMenu.addItem(withTitle: "Hide macclean", action: #selector(NSApplication.hide(_:)), keyEquivalent: "h")
        appMenu.addItem(.separator())
        appMenu.addItem(withTitle: "Quit macclean", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        appItem.submenu = appMenu

        let editItem = NSMenuItem()
        main.addItem(editItem)
        let editMenu = NSMenu(title: "Edit")
        editMenu.addItem(withTitle: "Copy", action: #selector(NSText.copy(_:)), keyEquivalent: "c")
        editMenu.addItem(withTitle: "Select All", action: #selector(NSText.selectAll(_:)), keyEquivalent: "a")
        editItem.submenu = editMenu

        let viewItem = NSMenuItem()
        main.addItem(viewItem)
        let viewMenu = NSMenu(title: "View")
        let reload = viewMenu.addItem(withTitle: "Reload", action: #selector(reloadPage(_:)), keyEquivalent: "r")
        reload.target = self
        viewItem.submenu = viewMenu

        let windowItem = NSMenuItem()
        main.addItem(windowItem)
        let windowMenu = NSMenu(title: "Window")
        windowMenu.addItem(withTitle: "Minimize", action: #selector(NSWindow.performMiniaturize(_:)), keyEquivalent: "m")
        windowItem.submenu = windowMenu

        NSApp.mainMenu = main
        NSApp.windowsMenu = windowMenu
    }

    // MARK: status page (shown before the engine is ready, or if it fails)

    private func showMessage(_ title: String, detail: String) {
        func esc(_ s: String) -> String {
            s.replacingOccurrences(of: "&", with: "&amp;")
             .replacingOccurrences(of: "<", with: "&lt;")
             .replacingOccurrences(of: ">", with: "&gt;")
        }
        let html = """
        <!DOCTYPE html><html><head><meta charset="utf-8"><style>
        body{font:15px -apple-system,sans-serif;color:#191B23;background:#FAF8FF;margin:0;
             height:100vh;display:flex;align-items:center;justify-content:center}
        @media (prefers-color-scheme: dark){body{color:#E1E2ED;background:#11131B}}
        div{max-width:600px;padding:24px} h1{font-size:20px;font-weight:600}
        pre{white-space:pre-wrap;font:12px ui-monospace,Menlo,monospace;opacity:.8}
        </style></head><body><div><h1>\(esc(title))</h1><pre>\(esc(detail))</pre></div></body></html>
        """
        webView.loadHTMLString(html, baseURL: nil)
    }
}

let app = NSApplication.shared
let delegate = AppDelegate()
app.delegate = delegate
app.setActivationPolicy(.regular)
app.run()
