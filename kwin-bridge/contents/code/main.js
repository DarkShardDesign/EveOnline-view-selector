/*
 * KWin bridge: EVE client swap/activate + keep-above for EVE View Selector app windows.
 */

function isEveWindow(w) {
    var caption = w.caption.toString();
    if (caption.indexOf("EVE - ") === 0) {
        return true;
    }
    var cls = w.resourceClass.toString().toLowerCase();
    return cls.indexOf("steam_app") >= 0 && caption.indexOf("EVE") >= 0;
}

function previewTitles() {
    var raw = readConfig("PreviewTitles", "[]");
    try {
        return JSON.parse(raw);
    } catch (e) {
        return [];
    }
}

function isEveViewAppWindow(w) {
    var c = w.caption.toString();
    if (c === "EVE View Selector — Setup") {
        return true;
    }
    if (c.indexOf("EVE View · ") === 0) {
        return true;
    }
    if (c.indexOf("EVE - ") === 0) {
        return false;
    }
    var titles = previewTitles();
    for (var i = 0; i < titles.length; i++) {
        if (c === titles[i]) {
            return true;
        }
    }
    var cls = w.resourceClass.toString().toLowerCase();
    var rname = w.resourceName.toString().toLowerCase();
    var id = cls + " " + rname;
    if (id.indexOf("eve-view-selector") >= 0) {
        return true;
    }
    if (id.indexOf("darksharddesign") >= 0) {
        return true;
    }
    return false;
}

function keepPreviewsEnabled() {
    return readConfig("KeepPreviewsAbove", "true") === "true";
}

function syncAppWindowKeepAbove(w) {
    if (!isEveViewAppWindow(w)) {
        return;
    }
    w.keepAbove = keepPreviewsEnabled();
}

function syncAllAppWindows() {
    workspace.windowList().forEach(syncAppWindowKeepAbove);
}

workspace.windowAdded.connect(syncAppWindowKeepAbove);
syncAllAppWindows();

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
    if (command.action === "sync_keep_above") {
        syncAllAppWindows();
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