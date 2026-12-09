"""Generate the Ogre overlay and native hit rectangles from the same layout."""

from pathlib import Path


ROOT = (85, 100, 830, 800)
CONTROLS = {
    'Refresh': (716, 124, 168, 54),
    'Search': (116, 200, 393, 58),
    'Population': (524, 200, 164, 58),
    'Slots': (704, 200, 180, 58),
    'Back': (116, 790, 106, 57),
    'Direct': (236, 790, 157, 57),
    'Hosting': (407, 790, 140, 57),
    'Previous': (560, 790, 99, 57),
    'Next': (783, 790, 101, 57),
}
HOST_CONTROLS = {
    'HostName': (116, 225, 370, 60),
    'HostBind': (511, 225, 373, 60),
    'HostPublic': (116, 358, 370, 60),
    'HostPublish': (511, 358, 373, 60),
    'HostBack': (116, 790, 106, 57),
    'HostStart': (568, 790, 154, 57),
    'HostJoin': (737, 790, 147, 57),
}
FIRST_ROW = (116, 316, 768, 65)
ROW_STRIDE = 72
ROW_COUNT = 6
JOIN = (774, 324, 98, 49)
PANEL_MATERIAL = 'GUIMat/StatsBlockCenter'
BUTTON_MATERIAL = 'GUIMat/ButtonUp'
BORDER = """border_material GUIMat/StatsBlockBorder
border_topleft_uv 0.0000 1.0000 0.1914 0.7969
border_top_uv 0.1914 1.0000 0.8086 0.7969
border_topright_uv 0.8086 1.0000 1.0000 0.7969
border_left_uv 0.0000 0.7969 0.1914 0.2148
border_right_uv 0.8086 0.7969 1.0000 0.2148
border_bottomleft_uv 0.0000 0.2148 0.1914 0.0000
border_bottom_uv 0.1914 0.2148 0.8086 0.0000
border_bottomright_uv 0.8086 0.2148 1.0000 0.0000"""


def geometry(rect):
    return '\n'.join(f'{key} {value / 1000:.3f}'
                     for key, value in zip(('left', 'top', 'width', 'height'), rect))


def panel(name, rect, material, body='', *, border=None):
    kind = 'BorderPanel' if border else 'Panel'
    frame = f'border_size {border}\n{BORDER}\n' if border else ''
    return (f'container {kind}(ServerList/{name})\n{{\n{geometry(rect)}\n'
            f'material {material}\n{frame}{body}\n}}\n')


def label(name, x, y, caption='', *, size=27, center=False, tone='body'):
    font, top, bottom = {
        'body': ('Tahoma', '0.92 1 1', '0.74 0.96 1'),
        'muted': ('Tahoma', '0.74 0.95 0.98', '0.62 0.88 0.94'),
        'title': ('TempusSans', '0.68 1 1', '0.12 0.88 0.92'),
        'button': ('TahomaBold', '0.69 1 1', '0.13 0.90 0.96'),
    }[tone]
    return (
        f'element TextArea(ServerList/{name})\n{{\n{geometry((x, y, 400, size + 8))}\n'
        f'font_name {font}\nchar_height {size / 1000:.3f}\n'
        f'colour_top {top}\ncolour_bottom {bottom}\n'
        f'alignment {"center" if center else "left"}\n'
        + (f'caption {caption}\n' if caption else '') + '}\n'
    )


def offset(rect, parent):
    x, y, width, height = rect
    return x - parent[0], y - parent[1], width, height


def control(name, rect, caption, *, field=False):
    x = 14 if field else rect[2] // 2
    size = 27 if field else 29
    y = (rect[3] - size) // 2
    text = label(name + 'Text', x, y, caption, size=size, center=not field,
                 tone='body' if field else 'button')
    return panel(name, rect, PANEL_MATERIAL if field else BUTTON_MATERIAL, text,
                 border='0.0025 0.0025 0.0033 0.0033' if field else None)


def overlay():
    body = label('Title', 415, 31, 'Select Server', size=48, center=True, tone='title')
    labels = {'Refresh': 'Refresh', 'Search': 'Search by name', 'Population': 'Players: Any', 'Slots': 'Slots: Any',
              'Back': 'Back', 'Direct': 'Direct Join', 'Hosting': 'Host Server',
              'Previous': 'Previous', 'Next': 'Next'}
    for name, rect in CONTROLS.items():
        body += control(name, offset(rect, ROOT), labels[name], field=name == 'Search')
    body += label('Page', 635, 705, size=24, center=True, tone='muted')
    body += label('NameHead', 48, 180, 'Server', size=24, tone='muted')
    body += label('PlayersHead', 486, 180, 'Players', size=24, center=True, tone='muted')
    body += label('PingHead', 600, 180, 'Ping', size=24, center=True, tone='muted')
    for row in range(ROW_COUNT):
        x, y, width, height = FIRST_ROW
        rect = x, y + row * ROW_STRIDE, width, height
        cells = label(f'Name{row}', 17, 18)
        cells += label(f'Players{row}', 455, 18, center=True)
        cells += label(f'Ping{row}', 569, 18, center=True)
        join = JOIN[0], JOIN[1] + row * ROW_STRIDE, JOIN[2], JOIN[3]
        cells += control(f'Join{row}', offset(join, rect), 'Join')
        body += panel(f'Row{row}', offset(rect, ROOT), PANEL_MATERIAL, cells)
    return ('Azoptaos/ServerList\n{\nzorder 494\n'
            + panel('Surface', ROOT, PANEL_MATERIAL, body, border='0.005 0.005 0.006665 0.006665')
            + hosting_panel() + '}\n')


def hosting_panel():
    body = label('HostTitle', 415, 31, 'Host Server', size=48, center=True, tone='title')
    body += label('HostNameLabel', 32, 90, 'World name', tone='muted')
    body += label('HostBindLabel', 427, 90, 'Local IPv4', tone='muted')
    body += label('HostPublicLabel', 32, 223, 'Public IPv4', tone='muted')
    body += label('HostPublishNote', 427, 332, 'Uses the directory if a host listing is installed.',
                  size=21, tone='muted')
    options = {
        'HostName': 'My World',
        'HostBind': '127.0.0.1 (this PC)',
        'HostPublic': 'Use the local or listed address',
        'HostPublish': 'Publish: Off',
        'HostBack': 'Back',
        'HostStart': 'Start Server',
        'HostJoin': 'Join Server',
    }
    for name, rect in HOST_CONTROLS.items():
        body += control(name, offset(rect, ROOT), options[name],
                        field=name in ('HostName', 'HostBind', 'HostPublic'))
    body += label('HostStatus', 32, 432, size=32)
    body += label('HostLocal', 32, 489, tone='muted')
    body += label('HostShare', 32, 539, tone='muted')
    return panel('HostSurface', ROOT, PANEL_MATERIAL, body, border='0.005 0.005 0.006665 0.006665')


def write_layout(folder):
    assets = folder / 'server-list'
    assets.mkdir(exist_ok=True)
    (assets / 'server-list.overlay').write_text(overlay(), encoding='ascii')
    rects = {**CONTROLS, 'Join': JOIN}
    definitions = '\n'.join(f'static const struct Rect {name.lower()} = {{{", ".join(map(str, rect))}}};'
                            for name, rect in rects.items())
    (folder / 'browser_layout.h').write_text(
        '/* Generated by browser_layout.py. */\n'
        f'#define ROW_COUNT {ROW_COUNT}\n#define ROW_STRIDE {ROW_STRIDE}\n{definitions}\n',
        encoding='ascii'
    )
    (folder / 'host_layout.h').write_text(
        '/* Generated by browser_layout.py. */\n'
        + '\n'.join(f'static const struct Rect {name.lower()} = {{{", ".join(map(str, rect))}}};'
                    for name, rect in HOST_CONTROLS.items()) + '\n',
        encoding='ascii'
    )


if __name__ == '__main__':
    write_layout(Path(__file__).parent)
