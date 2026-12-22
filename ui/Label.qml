import QtQuick
import qs.Commons
import qs.Commons as Commons

// Text as this panel writes it: plain, one line, the shell's font.
Text {
  property bool quiet: false
  textFormat: Text.PlainText
  color: quiet ? Qt.tint(Commons.Color.popups.text, Util.alpha(Commons.Color.popups.background, 0.36))
               : Commons.Color.popups.text
  font.family: Style.font.family
  font.pixelSize: Style.font.body
  elide: Text.ElideRight
}
