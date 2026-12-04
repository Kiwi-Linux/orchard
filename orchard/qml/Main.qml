import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ApplicationWindow {
    id: win
    width: 1060
    height: 720
    minimumWidth: 760
    minimumHeight: 500
    visible: true
    title: "Kiwi Orchard"

    readonly property color accent: "#5A8F29"
    readonly property color accentDark: "#1E4D2B"
    property string section: "explore"

    function go(sectionName) {
        section = sectionName
        search.text = ""
        if (sectionName === "explore") stack.replace(null, explorePage)
        else if (sectionName === "installed") stack.replace(null, listPage, { listTitle: qsTr("Installed"), fetch: () => backend.installed() })
        else if (sectionName === "updates") stack.replace(null, updatesPage)
        else if (sectionName === "settings") stack.replace(null, settingsPage)
    }
    function openApp(key) { stack.push(appPage, { key: key }) }
    function openCategory(c) { stack.push(listPage, { listTitle: c.name, fetch: () => backend.category(c.id) }) }

    Component.onCompleted: {
        if (startUpdates) go("updates")
        else if (startSearch) search.text = startSearch
    }
    Connections {
        target: backend
        function onLoadedChanged() { if (startApp) win.openApp(startApp) }
        function onMessage(text) { toast.show(text) }
    }

    header: ToolBar {
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 8; anchors.rightMargin: 8
            ToolButton {
                icon.name: "go-previous"
                enabled: stack.depth > 1
                onClicked: stack.pop()
                ToolTip.text: qsTr("Back"); ToolTip.visible: hovered
            }
            Item { Layout.fillWidth: true }
            TextField {
                id: search
                Layout.preferredWidth: Math.min(480, win.width * 0.45)
                placeholderText: backend.loaded ? qsTr("Search apps in Debian and Flathub") : qsTr("Loading the catalog…")
                enabled: backend.loaded
                onTextChanged: searchTimer.restart()
                Timer {
                    id: searchTimer
                    interval: 250
                    onTriggered: {
                        if (search.text.trim() === "") { if (win.section === "search") win.go("explore"); return }
                        win.section = "search"
                        stack.replace(null, listPage, { listTitle: qsTr("Results for “%1”").arg(search.text),
                                                        fetch: () => backend.search(search.text) })
                    }
                }
            }
            Item { Layout.fillWidth: true }
            Item { width: 40 }
        }
    }

    RowLayout {
        anchors.fill: parent
        spacing: 0

        // ---- navigation ------------------------------------------------------
        Rectangle {
            Layout.fillHeight: true
            Layout.preferredWidth: 200
            color: Qt.darker(palette.window, 1.06)
            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 10
                spacing: 2
                RowLayout {
                    Layout.margins: 8
                    spacing: 8
                    Image { source: "image://theme/kiwi-logo"; sourceSize.width: 28; sourceSize.height: 28 }
                    Label { text: "Orchard"; font.pixelSize: 18; font.bold: true }
                }
                Item { height: 8 }
                NavItem { name: "explore"; text: qsTr("Explore"); iconName: "compass" }
                NavItem { name: "installed"; text: qsTr("Installed"); iconName: "view-list-details" }
                NavItem { name: "updates"; text: qsTr("Updates"); iconName: "update-none"; badge: backend.updateCount }
                Item { Layout.fillHeight: true }
                NavItem { name: "settings"; text: qsTr("Settings"); iconName: "configure" }
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0
            StackView {
                id: stack
                Layout.fillWidth: true
                Layout.fillHeight: true
                initialItem: explorePage
                clip: true
            }
            // ---- running tasks ----------------------------------------------
            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: backend.working ? 52 : 0
                visible: backend.working
                color: Qt.darker(palette.window, 1.04)
                RowLayout {
                    anchors.fill: parent
                    anchors.margins: 10
                    spacing: 12
                    BusyIndicator { running: backend.working; Layout.preferredWidth: 28; Layout.preferredHeight: 28 }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2
                        Label { text: backend.status; elide: Text.ElideRight; Layout.fillWidth: true }
                        ProgressBar {
                            Layout.fillWidth: true
                            indeterminate: backend.progress < 0
                            value: Math.max(0, backend.progress)
                        }
                    }
                    Label { visible: backend.queue.length > 1; text: qsTr("%1 waiting").arg(backend.queue.length - 1); opacity: 0.7 }
                }
            }
        }
    }

    // ---- pages ----------------------------------------------------------------
    Component { id: explorePage; ExplorePage { } }
    Component { id: listPage; AppListPage { } }
    Component { id: appPage; AppPage { } }
    Component { id: updatesPage; UpdatesPage { } }
    Component { id: settingsPage; SettingsPage { } }

    // ---- small pieces -------------------------------------------------------
    component NavItem: ItemDelegate {
        property string name
        property string iconName
        property int badge: 0
        Layout.fillWidth: true
        highlighted: win.section === name
        icon.name: iconName
        onClicked: win.go(name)
        Rectangle {
            visible: badge > 0
            anchors.right: parent.right; anchors.rightMargin: 10
            anchors.verticalCenter: parent.verticalCenter
            width: Math.max(22, cnt.implicitWidth + 10); height: 20; radius: 10
            color: win.accent
            Label { id: cnt; anchors.centerIn: parent; text: badge; color: "white"; font.pixelSize: 11; font.bold: true }
        }
    }

    Popup {
        id: toast
        function show(t) { toastText.text = t; open(); toastTimer.restart() }
        x: (win.width - width) / 2
        y: win.height - height - 80
        padding: 12
        background: Rectangle { color: "#2b2b2b"; radius: 6; opacity: 0.95 }
        Label { id: toastText; color: "white"; wrapMode: Text.WordWrap; width: Math.min(implicitWidth, 560) }
        Timer { id: toastTimer; interval: 6000; onTriggered: toast.close() }
    }
}
