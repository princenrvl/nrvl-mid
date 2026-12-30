"""Finder's "Convert to Markdown" menu item. The menu entry itself is declared in Info.plist by build_mac.sh."""
import threading

import objc
from AppKit import NSApplication, NSPasteboardURLReadingFileURLsOnlyKey
from Foundation import NSURL, NSObject


class Provider(NSObject):
    def initWithAdd_(self, add):
        self = objc.super(Provider, self).init()
        self.add = add
        return self

    @objc.typedSelector(b"v@:@@o^@")
    def convertFiles_userData_error_(self, pasteboard, data, error):
        urls = pasteboard.readObjectsForClasses_options_([NSURL], {NSPasteboardURLReadingFileURLsOnlyKey: True})
        paths = [str(url.path()) for url in urls or []]
        # This runs on the main thread, and adding files waits for the page: doing both here would hang.
        threading.Thread(target=self.add, args=(paths,), daemon=True).start()
        return None


def register(add):
    provider = Provider.alloc().initWithAdd_(add)
    NSApplication.sharedApplication().setServicesProvider_(provider)
    return provider  # the caller must keep a reference
