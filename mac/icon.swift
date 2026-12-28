import Foundation
import CoreGraphics
import ImageIO
import UniformTypeIdentifiers
// Vector mark shared with the offline UI. Emit icon chunks at native scales.
func rounded(_ ctx:CGContext,_ rect:CGRect,_ r:CGFloat) {
    ctx.addPath(CGPath(roundedRect:rect,cornerWidth:r,cornerHeight:r,transform:nil))
    ctx.fillPath()
}
func render(_ pixels:Int) -> Data {
    let c=CGContext(data:nil,width:pixels,height:pixels,bitsPerComponent:8,bytesPerRow:pixels*4,space:CGColorSpaceCreateDeviceRGB(),bitmapInfo:CGImageAlphaInfo.premultipliedLast.rawValue)!
    let s=CGFloat(pixels)/1024
    c.scaleBy(x:s,y:s)
    c.setFillColor(red:0.046,green:0.263,blue:0.212,alpha:1)
    rounded(c,CGRect(x:86,y:86,width:852,height:852),193)
    c.setFillColor(red:0.717,green:0.957,blue:0.649,alpha:1)
    c.addLines(between:[CGPoint(x:244,y:656),CGPoint(x:512,y:788),CGPoint(x:780,y:656),CGPoint(x:512,y:524)])
    c.fillPath()
    c.setStrokeColor(red:0.93,green:1,blue:0.9,alpha:1)
    c.setLineWidth(68)
    c.setLineCap(.round)
    c.setLineJoin(.round)
    for y in [510,365]{
        c.addLines(between:[CGPoint(x:264,y:y),CGPoint(x:512,y:y-120),CGPoint(x:760,y:y)])
        c.strokePath()
    }
    let bytes=NSMutableData()
    let dest=CGImageDestinationCreateWithData(bytes,UTType.png.identifier as CFString,1,nil)!
    CGImageDestinationAddImage(dest,c.makeImage()!,nil)
    precondition(CGImageDestinationFinalize(dest))
    return bytes as Data
}
func chunk(_ name:String,_ data:Data)->Data{
    var n=UInt32(data.count+8).bigEndian
    return Data(name.utf8)+Data(bytes:&n,count:4)+data
}
var icons=Data()
for (code,side) in [("icp4",16),("icp5",32),("icp6",64),("ic07",128),("ic08",256),("ic09",512),("ic10",1024),("ic11",32),("ic12",64),("ic13",256),("ic14",512)] {
    icons.append(chunk(code,render(side)))
}
try chunk("icns",icons).write(to:URL(fileURLWithPath:CommandLine.arguments[1]))
