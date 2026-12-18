// Lists windows of one app: window ID, name, width, height, on screen.
// Usage: swift window-id.swift [AppName]   (default: Cursor)
import CoreGraphics

let app = CommandLine.arguments.dropFirst().first ?? "Cursor"
let windows = CGWindowListCopyWindowInfo([.optionAll], kCGNullWindowID) as! [[String: Any]]
for window in windows where (window[kCGWindowOwnerName as String] as? String) == app {
  let bounds = window[kCGWindowBounds as String] as? [String: Any] ?? [:]
  print(window[kCGWindowNumber as String] ?? "", window[kCGWindowName as String] ?? "", bounds["Width"] ?? "", bounds["Height"] ?? "", window[kCGWindowIsOnscreen as String] ?? "")
}
