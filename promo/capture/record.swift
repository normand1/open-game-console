import ScreenCaptureKit
import AVFoundation
import Foundation
class Recorder:NSObject,SCRecordingOutputDelegate {
 func recordingOutput(_ recordingOutput:SCRecordingOutput,didFailWithError error:Error){print(error);exit(1)}
 func recordingOutputDidStartRecording(_ recordingOutput:SCRecordingOutput){print("started");fflush(stdout)}
 func recordingOutputDidFinishRecording(_ recordingOutput:SCRecordingOutput){print("finished");exit(0)}
}
let rec=Recorder()
let content=try await SCShareableContent.excludingDesktopWindows(true,onScreenWindowsOnly:true)
let display=content.displays.first{$0.displayID==CGMainDisplayID()}!
let windows=content.windows.filter{($0.title=="My Games" && $0.owningApplication?.applicationName=="Finder") || ($0.title?.contains("Send games to open-game-console")==true && $0.owningApplication?.applicationName=="Google Chrome")}
for w in windows {print(w.title!,w.frame)}
guard windows.count==2 else {exit(1)}
let filter=SCContentFilter(display:display,including:windows)
let cfg=SCStreamConfiguration()
cfg.sourceRect=CGRect(x:0,y:168,width:1680,height:870)
cfg.width=2688;cfg.height=1392;cfg.minimumFrameInterval=CMTime(value:1,timescale:60);cfg.showsCursor=true
cfg.capturesAudio=false
let stream=SCStream(filter:filter,configuration:cfg,delegate:nil)
let out=SCRecordingOutputConfiguration()
out.outputURL=URL(fileURLWithPath:CommandLine.arguments[1]);out.outputFileType = .mp4
let record=SCRecordingOutput(configuration:out,delegate:rec)
try stream.addRecordingOutput(record)
try await stream.startCapture()
for _ in 0..<Int(CommandLine.arguments[2])! {
 try await Task.sleep(nanoseconds:1000000000)
 if FileManager.default.fileExists(atPath:CommandLine.arguments[1]+".stop"){break}
}
try await stream.stopCapture()
try await Task.sleep(nanoseconds:3000000000)
