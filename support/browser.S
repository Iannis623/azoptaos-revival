.intel_syntax noprefix
.code32
.text

.long browser_open, ignore_legacy_button, direct_next, browser_open
.long connect_login, connect_world, browser_key_pressed, browser_click, browser_tick

.equ show_server_overlay, 0x45efc0
.equ show_logon_overlay, 0x45e5b0
.equ finish_click, 0x4571da
.equ load_logon_fields, 0x4557d9
.equ show_start_overlay, 0x45f0f0
.equ utf8_constructor, 0x50898c
.equ utf8_destructor, 0x508b48
.equ crt_open, 0x5082f0
.equ crt_close, 0x5082ec
.equ crt_write, 0x5082b8
.equ overlay_manager, 0x508b30
.equ get_overlay_element, 0x508b34
.equ get_overlay_by_name, 0x508b38
.equ hide_overlay, 0x508b50
.equ show_overlay, 0x508b54
.equ string_constructor, 0x4055f0
.equ string_destructor, 0x432b30

.equ current, 0x54c000
.equ login_port, 0x54c008
.equ world_port, 0x54c00c
.equ direct_step, 0x54c820
.equ direct_record, 0x54c830
.equ direct_input, 0x54c870
.equ title_element, 0x54c880
.equ direct_gui, 0x54c884
.equ list_mode, 0x54c888
.equ list_overlay, 0x54c88c

browser_open:
    # Play and sign-in Back already pushed true for the displaced call.
    add esp, 4
    call open_list
    jmp finish_click

open_list:
    mov [direct_gui], ebx
    mov dword ptr [list_mode], 1
    call directory_open
    ret

close_list:
    mov dword ptr [list_mode], 0
    call directory_close
    ret

back_to_menu:
    call close_list
    push 1
    mov ecx, ebx
    call show_start_overlay
    ret

# The normal click handler's SEH frame and preserved registers are in place.
browser_click:
    cmp dword ptr [list_mode], 0
    je .native_click
    push dword ptr [ebx + 0x5a0]           # normalized cursor Y
    push dword ptr [ebx + 0x59c]           # normalized cursor X
    call directory_click
    add esp, 8
    test eax, eax
    jz finish_click
    cmp eax, 2
    je direct_open
    cmp eax, 1
    jne join_record
    call back_to_menu
    jmp finish_click
.native_click:
    mov edi, dword ptr [0x508b44]
    jmp 0x4555e7

browser_tick:
    cmp dword ptr [list_mode], 0
    je .native_tick
    cmp byte ptr [ecx + 0x5a4], 0          # keep the pressed row fixed until release
    jne .native_tick
    push ecx
    call directory_tick
    pop ecx
.native_tick:
    jmp 0x4673c0

ignore_legacy_button:
    jmp finish_click

join_record:
    mov [current], eax
    push 0x180
    push 0x8301
    push offset address_file
    call dword ptr [crt_open]
    add esp, 12
    test eax, eax
    js .join_done
    push eax                         # descriptor for _close
    push 32
    push dword ptr [current]
    push eax
    call dword ptr [crt_write]
    add esp, 12
    xchg eax, [esp]                   # keep write result below _close argument
    push eax
    call dword ptr [crt_close]
    add esp, 4
    pop eax
    cmp eax, 32
    jne .join_done
    mov ecx, [current]
    movzx eax, word ptr [ecx + 16]
    mov [login_port], eax
    movzx eax, word ptr [ecx + 18]
    mov [world_port], eax
    cmp dword ptr [list_mode], 0
    je .hide_direct_form
    call close_list
.hide_direct_form:
    mov dword ptr [direct_step], 0
    push 0
    mov ecx, ebx
    call show_server_overlay
    push 1
    mov ecx, ebx
    call show_logon_overlay
    jmp load_logon_fields
.join_done:
    jmp finish_click

direct_open:
    call close_list
    push 1
    mov ecx, ebx
    call show_server_overlay
    call begin_direct
    cmp dword ptr [title_element], 0
    jne .title_ready
    push offset title_name
    call overlay_element
    add esp, 4
    mov [title_element], eax
.title_ready:
    call draw_direct
    jmp finish_click

direct_next:
    cmp dword ptr [direct_step], 0
    je finish_click
    call advance_direct
    cmp eax, 2
    je .direct_connect
    test eax, eax
    jz .invalid
    call draw_direct
    jmp finish_click
.invalid:
    mov eax, offset invalid_port
    cmp dword ptr [direct_step], 1
    jne .show_invalid
    mov eax, offset invalid_address
.show_invalid:
    push eax
    push dword ptr [title_element]
    call set_caption
    jmp finish_click
.direct_connect:
    mov eax, direct_record
    jmp join_record

draw_direct:
    mov eax, [direct_step]
    push dword ptr [direct_titles + 4*eax - 4]
    push dword ptr [title_element]
    call set_caption
    mov eax, offset direct_input
    cmp byte ptr [eax], 0
    jne .input_caption
    mov eax, offset input_label
.input_caption:
    push eax
    push dword ptr [ebx + 0x3a8]
    call set_caption
    mov eax, offset next_label
    cmp dword ptr [direct_step], 3
    jne .action
    mov eax, offset join_label
.action:
    push eax
    push dword ptr [ebx + 0x3ac]
    call set_caption
    ret

# OIS KeyListener::keyPressed(this, KeyEvent &) is a thiscall. Outside the
# two overlays, replay the displaced SEH instructions before resuming the game.
browser_key_pressed:
    cmp dword ptr [direct_step], 0
    jne .form_key
    cmp dword ptr [list_mode], 0
    jne .list_key
    push -1
    mov eax, fs:[0]
    jmp 0x4bcdb8
.list_key:
    push ebx
    mov ebx, [direct_gui]
    mov eax, [esp + 8]
    push dword ptr [eax + 12]
    push dword ptr [eax + 8]
    call directory_key
    add esp, 8
    test eax, eax
    jz .key_done
    call back_to_menu
    jmp .key_done
.form_key:
    push ebx
    mov ebx, [direct_gui]
    mov eax, [esp + 8]
    push dword ptr [eax + 8]
    call edit_direct
    add esp, 4
    test eax, eax
    jz .key_done
    cmp eax, 2
    je .cancel
    call draw_direct
    jmp .key_done
.cancel:
    mov dword ptr [direct_step], 0
    push 0
    mov ecx, ebx
    call show_server_overlay
    call open_list
.key_done:
    pop ebx
    mov eax, 1
    ret 4

# Replace the original fixed port only on the address-override branch.
# PUSH and JMP preserve the ABI and the condition flags used by the caller.
connect_login:
    push dword ptr [login_port]
    jmp 0x4784a0

connect_world:
    push dword ptr [world_port]
    jmp 0x478053

.global overlay_element, browser_overlay, caption

# Create a temporary MSVC std::string for Ogre's thiscall lookups.
overlay_element:
    xor eax, eax
    jmp lookup_ogre
lookup_overlay:
    mov eax, 1
lookup_ogre:
    push esi
    push edi
    mov esi, eax
    mov eax, [esp + 12]
    sub esp, 24
    mov ecx, esp
    push eax
    call string_constructor
    mov edi, esp
    test esi, esi
    jnz .overlay_lookup
    push 0
    push edi
    call dword ptr [overlay_manager]
    mov ecx, eax
    call dword ptr [get_overlay_element]
    jmp .store_lookup
.overlay_lookup:
    push edi
    call dword ptr [overlay_manager]
    mov ecx, eax
    call dword ptr [get_overlay_by_name]
.store_lookup:
    mov esi, eax
    mov ecx, edi
    call string_destructor
    mov eax, esi
    add esp, 24
    pop edi
    pop esi
    ret

browser_overlay:
    mov ecx, [list_overlay]
    test ecx, ecx
    jnz .visibility
    push offset overlay_name
    call lookup_overlay
    add esp, 4
    mov ecx, eax
    mov [list_overlay], ecx
.visibility:
    cmp dword ptr [esp + 4], 0
    je .hide
    jmp dword ptr [show_overlay]
.hide:
    jmp dword ptr [hide_overlay]

caption:
    mov eax, [esp + 4]
    push dword ptr [esp + 8]
    push eax
    call set_caption
    ret

# set_caption(OverlayElement *, const char *), callee pops 8 bytes.
set_caption:
    push ebp
    mov ebp, esp
    sub esp, 0x40
    push dword ptr [ebp + 12]
    lea ecx, [ebp - 0x40]
    call dword ptr [utf8_constructor]
    lea eax, [ebp - 0x40]
    mov ecx, dword ptr [ebp + 8]
    mov edx, [ecx]
    push eax
    call dword ptr [edx + 0x70]
    lea ecx, [ebp - 0x40]
    call dword ptr [utf8_destructor]
    leave
    ret 8

direct_titles: .long address_title, login_title, world_title
title_name:    .asciz "GUI/ServerBoxText"
overlay_name:  .asciz "Azoptaos/ServerList"
address_title: .asciz "IPv4 Address"
login_title:   .asciz "Login UDP Port"
world_title:   .asciz "World UDP Port"
invalid_address: .asciz "Invalid IPv4"
invalid_port:  .asciz "Invalid Port"
input_label:   .asciz "Type here"
join_label:    .asciz "Join"
next_label:    .asciz "Next"
address_file:  .asciz "localIP.txt"
