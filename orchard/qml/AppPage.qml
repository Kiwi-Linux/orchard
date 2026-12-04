import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ScrollView {
    id: page
    property string key
    property var app: ({})
    property int sel: 0
    readonly property var v: app.variants ? app.variants[sel] : null
    contentWidth: availableWidth

    function reload() {
        var keepSel = app.variants !== undefined
        app = backend.app(key)
        if (!keepSel && app.variants) sel = app.preferred
    }
    Component.onCompleted: reload()
    Connections {
        target: backend
        function onAppsChanged() { page.reload() }
    }

    ColumnLayout {
        width: page.availableWidth
        spacing: 14
        visible: page.v !== null

        RowLayout {
            Layout.margins: 24
            Layout.bottomMargin: 0
            spacing: 18
            Image {
                Layout.preferredWidth: 96; Layout.preferredHeight: 96
                source: page.v ? page.v.icon : ""
                sourceSize.width: 96; sourceSize.height: 96
                fillMode: Image.PreserveAspectFit
                onStatusChanged: if (status === Image.Error) source = "image://theme/application-x-executable"
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                Label { text: page.app.name || ""; font.pixelSize: 26; font.bold: true }
                Label { text: page.app.summary || ""; opacity: 0.8; wrapMode: Text.WordWrap; Layout.fillWidth: true }
                Label { visible: page.v && page.v.developer !== ""; text: page.v ? page.v.developer : ""; opacity: 0.6 }
            }
            ColumnLayout {
                spacing: 6
                Button {
                    visible: page.v && !page.v.installed
                    enabled: !page.app.busy
                    text: page.app.busy ? qsTr("Waiting…") : qsTr("Install")
                    highlighted: true
                    icon.name: "download"
                    onClicked: backend.install(page.key, page.sel)
                }
                Button {
                    visible: page.v && page.v.installed && page.v.launchable
                    text: qsTr("Open")
                    highlighted: true
                    onClicked: backend.launch(page.key, page.sel)
                }
                Button {
                    visible: page.v && page.v.installed
                    enabled: !page.app.busy
                    text: page.app.busy ? qsTr("Waiting…") : qsTr("Remove")
                    icon.name: "edit-delete"
                    onClicked: backend.remove(page.key, page.sel)
                }
            }
        }

        // where to get it from
        RowLayout {
            Layout.leftMargin: 24
            visible: page.app.variants && page.app.variants.length > 1
            spacing: 6
            Label { text: qsTr("Source:"); opacity: 0.7 }
            Repeater {
                model: page.app.variants || []
                delegate: Button {
                    checkable: true
                    checked: index === page.sel
                    autoExclusive: true
                    text: modelData.source + (modelData.version ? " " + modelData.version : "") + (modelData.installed ? " ✓" : "")
                    onClicked: page.sel = index
                }
            }
        }
        Label {
            Layout.leftMargin: 24
            visible: page.app.variants && page.app.variants.length === 1
            text: page.v ? (page.v.version ? qsTr("From %1, version %2").arg(page.v.source).arg(page.v.version)
                                          : qsTr("From %1").arg(page.v.source)) : ""
            opacity: 0.7
        }

        Image {
            Layout.leftMargin: 24; Layout.rightMargin: 24
            Layout.fillWidth: true
            Layout.maximumWidth: 900
            Layout.preferredHeight: status === Image.Ready ? Math.min(500, width * implicitHeight / Math.max(1, implicitWidth)) : 0
            visible: page.v && page.v.screenshot !== "" && status === Image.Ready
            source: page.v ? page.v.screenshot : ""
            fillMode: Image.PreserveAspectFit
            asynchronous: true
            horizontalAlignment: Image.AlignLeft
        }

        Label {
            Layout.leftMargin: 24; Layout.rightMargin: 24
            Layout.fillWidth: true
            Layout.maximumWidth: 900
            textFormat: Text.RichText
            wrapMode: Text.WordWrap
            text: page.v ? page.v.description : ""
            onLinkActivated: link => Qt.openUrlExternally(link)
        }

        GridLayout {
            Layout.margins: 24
            Layout.topMargin: 0
            columns: 2
            columnSpacing: 16
            Label { text: qsTr("Package"); opacity: 0.6 }
            Label { text: page.v ? page.v.ref : ""; font.family: "monospace" }
            Label { text: qsTr("License"); opacity: 0.6; visible: page.v && page.v.license !== "" }
            Label { text: page.v ? page.v.license : ""; visible: page.v && page.v.license !== "" }
            Label { text: qsTr("Website"); opacity: 0.6; visible: page.v && page.v.homepage !== "" }
            Label {
                visible: page.v && page.v.homepage !== ""
                text: page.v ? "<a href=\"" + page.v.homepage + "\">" + page.v.homepage + "</a>" : ""
                onLinkActivated: link => Qt.openUrlExternally(link)
            }
        }
    }
}
