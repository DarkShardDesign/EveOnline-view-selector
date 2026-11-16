/*
 * KWin bridge: runs activate/swap commands from ~/.config/kwinscriptrc
 * [Script-eve-view-bridge] Command=...
 */

function isEveWindow(w) {
    var caption = w.caption.toString();
    if (caption.indexOf("EVE - ") === 0) {
        return true;
    }
    var cls = w.resourceClass.toString().toLowerCase();
    return cls.indexOf("steam_app") >= 0 && caption.indexOf("EVE") >= 0;
}

function findWindow(id) {
    var found = null;
    workspace.windowList().forEach(function (w) {
        if (w.internalId.toString() === id) {
            found = w;
        }
    });
    return found;
}

function runCommand() {
    var cmd = readConfig("Command", "");
    if (!cmd) {
        return;
    }
    var command;
    try {
        command = JSON.parse(cmd);
    } catch (e) {
        return;
    }
    if (!command.id) {
        return;
    }
    var target = findWindow(command.id);
    if (!target) {
        return;
    }
    if (target.minimized) {
        target.minimized = false;
    }
    if (command.action === "swap") {
        var active = null;
        workspace.windowList().forEach(function (win) {
            if (isEveWindow(win) && win.active) {
                active = win;
            }
        });
        if (active && active.internalId.toString() !== command.id) {
            var gActive = active.frameGeometry;
            var gTarget = target.frameGeometry;
            active.frameGeometry = gTarget;
            target.frameGeometry = gActive;
        }
    }
    target.desktop = workspace.currentDesktop;
    workspace.activeWindow = target;
}

runCommand();