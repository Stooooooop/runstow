import Cocoa
import WebKit

// Restrict the bridge to the bundled document. Bookmarks, permissions and
// paths are deliberately not persisted or accepted from imported reports.
typealias Object = [String:Any]
typealias Reply = (Any?, String?) -> Void
final class App: NSObject, NSApplicationDelegate, WKScriptMessageHandlerWithReply, WKNavigationDelegate {
    var window: NSWindow!
    var web: WKWebView!
    var root: String?
    var trees: [String] = []
    var sample: String?
    var snap: String?
    var sha: String?
    var output: String?
    var busy = false
    var loaded = false
    var appMenu: NSMenu {
        let main = NSMenu()
        func submenu(_ name:String) -> NSMenu {
            let menu=NSMenu(title:name)
            let item=NSMenuItem()
            item.submenu=menu
            main.addItem(item)
            return menu
        }
        let app = submenu("RunStow")
        app.addItem(withTitle:"关于 RunStow",action:#selector(NSApplication.orderFrontStandardAboutPanel(_:)),keyEquivalent:"")
        app.addItem(.separator())
        app.addItem(withTitle:"隐藏 RunStow",action:#selector(NSApplication.hide(_:)),keyEquivalent:"h")
        app.addItem(withTitle:"退出 RunStow",action:#selector(NSApplication.terminate(_:)),keyEquivalent:"q")
        let edit = submenu("编辑")
        for (name,action,key) in [("复制","copy:","c"),("剪切","cut:","x"),("粘贴","paste:","v"),("全选","selectAll:","a")] {
            edit.addItem(withTitle:name,action:Selector(action),keyEquivalent:key)
        }
        let win = submenu("窗口")
        win.addItem(withTitle:"最小化",action:#selector(NSWindow.performMiniaturize(_:)),keyEquivalent:"m")
        win.addItem(withTitle:"关闭",action:#selector(NSWindow.performClose(_:)),keyEquivalent:"w")
        return main
    }
    func applicationDidFinishLaunching(_ notification:Notification) {
        NSApp.mainMenu = appMenu
        let config = WKWebViewConfiguration()
        config.websiteDataStore = .nonPersistent()
        config.userContentController.addScriptMessageHandler(self,contentWorld:.page,name:"runstow")
        web = WKWebView(frame:.zero,configuration:config)
        web.navigationDelegate = self
        let bounds = NSScreen.main?.visibleFrame ?? NSRect(x:0,y:0,width:1280,height:850)
        let rect = NSRect(x:0,y:0,width:min(1220,bounds.width-48),height:min(834,bounds.height-60))
        window = NSWindow(contentRect:rect,styleMask:[.titled,.closable,.miniaturizable,.resizable],backing:.buffered,defer:false)
        window.title="RunStow"
        window.contentMinSize=NSSize(width:900,height:590)
        window.isReleasedWhenClosed=false
        window.contentView=web
        window.center()
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps:true)
        guard let url=Bundle.main.url(forResource:"RunStow",withExtension:"html"),
              let page=try? String(contentsOf:url,encoding:.utf8) else {
            let a=NSAlert()
            a.messageText="找不到本地界面，请重新解压完整应用。"
            a.runModal()
            NSApp.terminate(nil)
            return
        }
        web.loadHTMLString(page,baseURL:nil)
    }
    func webView(_ webView:WKWebView,decidePolicyFor action:WKNavigationAction,decisionHandler:@escaping (WKNavigationActionPolicy)->Void) {
        let ok = !loaded && action.targetFrame?.isMainFrame==true && action.request.url?.absoluteString=="about:blank"
        if ok {loaded=true}
        decisionHandler(ok ? .allow : .cancel)
    }
    func applicationShouldTerminateAfterLastWindowClosed(_ sender:NSApplication) -> Bool { true }
    func applicationShouldTerminate(_ sender:NSApplication) -> NSApplication.TerminateReply {
        if busy {
            let alert=NSAlert()
            alert.messageText="RunStow 正在工作"
            alert.informativeText="请等当前操作完成后再退出。"
            alert.runModal()
            window.makeKeyAndOrderFront(nil)
            return .terminateCancel
        }
        return .terminateNow
    }
    func choose(_ title:String,save:Bool=false,callback:@escaping(String?)->Void) {
        let p=NSOpenPanel()
        p.canChooseDirectories=true
        p.canChooseFiles=false
        p.canCreateDirectories=save
        p.allowsMultipleSelection=false
        p.message=title
        p.prompt=save ? "选择位置" : "打开"
        p.beginSheetModal(for:window){ result in
            callback(result == .OK ? p.url?.resolvingSymlinksInPath().path : nil)
        }
    }
    static func call(_ params:Object) -> Object {
        do {
            guard let file=Bundle.main.url(forResource:"runstow",withExtension:"py") else {return ["error":"缺少本地引擎。"]}
            let task=Process()
            task.executableURL=URL(fileURLWithPath:"/usr/bin/python3")
            task.arguments=["-I","-B",file.path,"bridge"]
            task.environment=["PATH":"/usr/bin:/bin:/usr/sbin:/sbin","HOME":NSHomeDirectory(),"TMPDIR":NSTemporaryDirectory(),"LANG":"en_US.UTF-8"]
            task.currentDirectoryURL=URL(fileURLWithPath:NSTemporaryDirectory())
            let input=Pipe(),output=Pipe()
            task.standardInput=input
            task.standardOutput=output
            task.standardError=FileHandle.nullDevice
            let payload=try JSONSerialization.data(withJSONObject:params)
            try task.run()
            try input.fileHandleForWriting.write(contentsOf:payload)
            try input.fileHandleForWriting.close()
            let data=output.fileHandleForReading.readDataToEndOfFile()
            task.waitUntilExit()
            if data.isEmpty {return ["error":"引擎未返回数据。请确认已安装 Apple 命令行工具、Python 3.9+ 和 Git。"]}
            let object=try JSONSerialization.jsonObject(with:data)
            return object as? Object ?? ["error":"无效结果。"]
        } catch {return ["error":error.localizedDescription]}
    }
    func execute(_ params:Object,_ reply:@escaping Reply){
        busy=true
        DispatchQueue.global(qos:.userInitiated).async {
            let result=App.call(params)
            DispatchQueue.main.async {
                self.busy=false
                if let error=result["error"] as? String {reply(nil,error);return}
                if let path=result["root"] as? String {
                    self.root=path
                    self.trees=(result["trees"] as? [Object] ?? []).compactMap{$0["path"] as? String}
                    if params["action"] as? String=="demo" {self.sample=path}
                }
                if let path=result["snapshot"] as? String {
                    self.snap=path
                    self.sha=result["digest"] as? String
                    self.output=path
                }
                if let path=result["restored"] as? String {self.output=path}
                reply(result,nil)
            }
        }
    }
    func userContentController(_ userContentController:WKUserContentController,didReceive message:WKScriptMessage,replyHandler reply:@escaping Reply){
        guard message.frameInfo.isMainFrame, !busy, let req=message.body as? Object,let action=req["action"] as? String else {
            reply(nil,"操作正在进行中。"); return
        }
        switch action {
        case "choose":
            choose("选择可信的 Git 仓库或工作树。只读扫描，不会移除文件。") { path in
                guard let p=path else {reply(["cancelled":true],nil);return}
                self.execute(["action":"scan","root":p],reply)
            }
        case "refresh":
            guard let p=root else {reply(nil,"尚未选择工作树。");return}
            execute(["action":"scan","root":p,"includeCache":req["includeCache"] as? Bool ?? false],reply)
        case "tree":
            guard let index=req["index"] as? Int, trees.indices.contains(index) else {reply(nil,"请重新扫描。");return}
            execute(["action":"scan","root":trees[index]],reply)
        case "demo":
            if let path=sample,FileManager.default.fileExists(atPath:path){
                execute(["action":"scan","root":path],reply)
            } else {
                execute(["action":"demo","parent":NSTemporaryDirectory()],reply)
            }
        case "pack":
            guard let p=root,let plan=req["plan"] as? Object else {reply(nil,"请先选择工作树。");return}
            choose("选择仓库外的备份位置。将新建独立文件夹，文件不加密。",save:true){ path in
                guard let dest=path else {reply(["cancelled":true],nil);return}
                self.execute(["action":"pack","parent":dest,"root":p,"plan":plan],reply)
            }
        case "verify":
            choose("选择包含 manifest.json 的 RunStow 备份文件夹。"){ path in
                guard let p=path else {reply(["cancelled":true],nil);return}
                self.execute(["action":"verify","snapshot":p],reply)
            }
        case "restore":
            guard let p=snap,let digest=sha else {reply(nil,"请先核验备份。");return}
            choose("选择恢复位置。只会写入新建的 Recovered 文件夹。",save:true){ path in
                guard let dest=path else {reply(["cancelled":true],nil);return}
                self.execute(["action":"restore","parent":dest,"snapshot":p,"digest":digest],reply)
            }
        case "show":
            if let p=output {NSWorkspace.shared.activateFileViewerSelecting([URL(fileURLWithPath:p)])}
            reply([:],nil)
        default: reply(nil,"不支持此操作。")
        }
    }
}

let app=NSApplication.shared
let delegate=App()
app.delegate=delegate
app.setActivationPolicy(.regular)
app.run()
