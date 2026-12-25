import QtQuick

// Two tiled images that scroll seamlessly for parallax layers.
Item {
  id: tile

  required property string source
  required property real offsetX
  required property real tileW

  anchors.fill: parent

  Image {
    width: tile.tileW
    height: parent.height
    x: tile.offsetX
    source: tile.source
    fillMode: Image.Stretch
    smooth: true
    mipmap: true
    cache: true
    asynchronous: true
  }

  Image {
    width: tile.tileW
    height: parent.height
    x: tile.offsetX - tile.tileW
    source: tile.source
    fillMode: Image.Stretch
    smooth: true
    mipmap: true
    cache: true
    asynchronous: true
  }
}