import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Page {
    background: null

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 16
        spacing: 12

        RowLayout {
            Layout.fillWidth: true
            Label {
                Layout.fillWidth: true
                text: backend.checking ? qsTr("Looking for updates…")
                    : backend.updateCount === 1 ? qsTr("1 update available")
                    : backend.updateCount ? qsTr("%1 updates available").arg(backend.updateCount) : qsTr("Everything is up to date")
                font.pixelSize: 18; font.bold: true
            }
            Button {
                text: qsTr("Check now")
                icon.name: "view-refresh"
                enabled: !backend.working && !backend.checking
                onClicked: backend.checkUpdates(true)
            }
            Button {
                text: backend.rcBugs.length ? qsTr("Update anyway") : qsTr("Update all")
                highlighted: backend.rcBugs.length === 0
                icon.name: "update-none"
                enabled: backend.updateCount > 0 && !backend.working
                onClicked: backend.upgradeAll()
            }
        }

        // Release-critical bugs in the pending updates (Testing and Sid only)
        Label {
            Layout.fillWidth: true
            visible: backend.bugCheck === "checking"
            opacity: 0.7
            text: qsTr("Checking Debian's bug tracker for serious bugs in these updates…")
        }
        Label {
            Layout.fillWidth: true
            visible: backend.bugCheck === "error"
            opacity: 0.7
            wrapMode: Text.WordWrap
            text: qsTr("Couldn't reach Debian's bug tracker, so these updates weren't checked for known serious bugs.")
        }
        Frame {
            Layout.fillWidth: true
            visible: backend.rcBugs.length > 0
            background: Rectangle {
                radius: 6
                color: Qt.rgba(0.95, 0.6, 0.1, 0.12)
                border.color: Qt.rgba(0.95, 0.6, 0.1, 0.6)
            }
            ColumnLayout {
                anchors.fill: parent
                spacing: 6
                RowLayout {
                    Image {
                        source: "image://theme/dialog-warning"
                        sourceSize: Qt.size(22, 22)
                    }
                    Label {
                        Layout.fillWidth: true
                        font.bold: true
                        wrapMode: Text.WordWrap
                        text: backend.rcBugs.length === 1
                              ? qsTr("1 serious bug is reported against these updates")
                              : qsTr("%1 serious bugs are reported against these updates").arg(backend.rcBugs.length)
                    }
                }
                Label {
                    Layout.fillWidth: true
                    wrapMode: Text.WordWrap
                    opacity: 0.8
                    text: qsTr("Debian Testing and Sid sometimes get broken packages for a few days. You can wait and check again later, or update anyway: you can undo an update from this page.")
                }
                Repeater {
                    model: backend.rcBugs.slice(0, 8)
                    delegate: ItemDelegate {
                        Layout.fillWidth: true
                        padding: 4
                        onClicked: backend.openUrl(modelData.url)
                        contentItem: RowLayout {
                            Label { text: modelData.package; font.bold: true }
                            Label {
                                Layout.fillWidth: true
                                text: "#" + modelData.bug + ": " + modelData.title
                                elide: Text.ElideRight
                            }
                            Label { text: modelData.severity; opacity: 0.6; font.pixelSize: 12 }
                        }
                        ToolTip.visible: hovered
                        ToolTip.text: qsTr("Open %1").arg(modelData.url)
                    }
                }
                Label {
                    visible: backend.rcBugs.length > 8
                    opacity: 0.7
                    text: qsTr("… and %1 more").arg(backend.rcBugs.length - 8)
                }
            }
        }

        ListView {
            id: list
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            model: backend.updates
            delegate: ItemDelegate {
                width: list.width
                contentItem: RowLayout {
                    Label { text: modelData.name; Layout.fillWidth: true; elide: Text.ElideRight }
                    Label { text: modelData.detail; opacity: 0.6; font.pixelSize: 12 }
                    Label { text: modelData.source; opacity: 0.6; font.pixelSize: 12; Layout.preferredWidth: 60 }
                }
            }
            ScrollBar.vertical: ScrollBar { }
        }

        // Undo the most recent apt change (snapper pre/post pair)
        Frame {
            Layout.fillWidth: true
            visible: backend.lastChange.post !== undefined
            RowLayout {
                anchors.fill: parent
                spacing: 12
                Image {
                    source: "image://theme/edit-undo"
                    sourceSize: Qt.size(22, 22)
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    Label {
                        Layout.fillWidth: true
                        font.bold: true
                        text: qsTr("Last software change: %1").arg((backend.lastChange.date || "").slice(0, 16))
                    }
                    Label {
                        Layout.fillWidth: true
                        opacity: 0.7
                        elide: Text.ElideRight
                        text: (backend.lastChange.packages || []).length
                              ? qsTr("%1 packages: %2").arg(backend.lastChange.packages.length)
                                .arg(backend.lastChange.packages.slice(0, 6).join(", ")
                                     + (backend.lastChange.packages.length > 6 ? ", …" : ""))
                              : qsTr("Something went wrong after updating? Put the system back as it was before.")
                    }
                }
                Button {
                    text: qsTr("Undo last update…")
                    enabled: !backend.working
                    onClicked: undoDialog.open()
                }
            }
        }
    }

    Dialog {
        id: undoDialog
        anchors.centerIn: parent
        width: Math.min(parent.width - 48, 480)
        modal: true
        title: qsTr("Undo the last update?")
        Label {
            width: parent.width
            wrapMode: Text.WordWrap
            text: qsTr("System files go back to how they were before the update of %1. Your files in your home folder are not touched, and the current state is saved as a snapshot first.").arg((backend.lastChange.date || "").slice(0, 16))
                  + "\n\n" + qsTr("Restart your computer afterwards. The next update will offer the same versions again, so if they caused trouble, wait a few days before updating.")
        }
        footer: DialogButtonBox {
            Button {
                text: qsTr("Undo update")
                highlighted: true
                DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole
            }
            Button {
                text: qsTr("Cancel")
                DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
            }
        }
        onAccepted: backend.undoLastUpdate()
    }
}
