#import <Foundation/Foundation.h>
#import <mach-o/dyld.h>
#import "litehook.h"

// Swift entry points (see SideStoreTextBridge.swift). Only addresses are used here.
extern void STSwiftUITextStringProtocol(void);
// SwiftUI Text.init<S: StringProtocol>(_:)
extern void STOriginalTextStringProtocol(void)
    __asm__("_$s7SwiftUI4TextVyACxcSyRzlufC");

static void STBindSwiftUIImports(const struct mach_header *header, intptr_t slide) {
    (void)slide;
    if (header != _dyld_get_image_header(0)) return;
    litehook_rebind_symbol((const mach_header_u *)header,
        (void *)STOriginalTextStringProtocol,
        (void *)STSwiftUITextStringProtocol,
        NULL);
}

__attribute__((constructor))
static void STRegisterSwiftUIImports(void) {
    _dyld_register_func_for_add_image(STBindSwiftUIImports);
}
