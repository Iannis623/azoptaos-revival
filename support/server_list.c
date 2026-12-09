/* Native directory view for the Azoptaos 1.6 Ogre overlay. */

#include "browser_ui.h"
#include "browser_layout.h"

enum { MAX_SERVERS = 32, UNKNOWN = 65535, BACK = 1, DIRECT = 2 };

struct Server {
    char address[16];
    unsigned short login_port, world_port, players, capacity, ping;
    char reserved[6];
    char name[32];
};
_Static_assert(sizeof(struct Server) == 64, "server snapshot record size");

struct Row { void *panel, *name, *players, *ping; };

struct Directory {
    unsigned count, page, last_page, last_poll, length;
    unsigned focused, has_players, has_room, refresh_pending, host_panel;
    char query[25];
    void *search_text, *population_text, *slots_text, *page_text;
    void *previous_button, *next_button, *refresh_text, *root;
    struct Row rows[ROW_COUNT];
    struct Server *visible[ROW_COUNT];
};

static struct Directory * const list = (struct Directory *)0x54c8a0;
static struct Server * const servers = (struct Server *)0x54c010;

extern void browser_overlay(int show);

typedef void __attribute__((thiscall)) (*Visibility)(void *);

void visible(void *element, int show)
{
    Visibility *methods = *(Visibility **)element;
    methods[show ? 0x24 / 4 : 0x28 / 4](element);
}

static void *row_element(const char *name, unsigned index)
{
    char path[32];
    unsigned position = 0;
    while (name[position]) {
        path[position] = name[position];
        ++position;
    }
    path[position++] = '0' + index;
    path[position] = 0;
    return overlay_element(path);
}

static void initialize(void)
{
    if (list->search_text)
        return;
    list->root = overlay_element("ServerList/Surface");
    list->search_text = overlay_element("ServerList/SearchText");
    list->population_text = overlay_element("ServerList/PopulationText");
    list->slots_text = overlay_element("ServerList/SlotsText");
    list->page_text = overlay_element("ServerList/Page");
    list->previous_button = overlay_element("ServerList/Previous");
    list->next_button = overlay_element("ServerList/Next");
    list->refresh_text = overlay_element("ServerList/RefreshText");
    for (unsigned index = 0; index < ROW_COUNT; ++index) {
        struct Row *row = &list->rows[index];
        row->panel = row_element("ServerList/Row", index);
        row->name = row_element("ServerList/Name", index);
        row->players = row_element("ServerList/Players", index);
        row->ping = row_element("ServerList/Ping", index);
    }
}

static int fold(int c)
{
    return (c >= 'A' && c <= 'Z') ? c + ('a' - 'A') : c;
}

static int matches(const struct Server *server)
{
    if (list->has_players && (server->players == 0 || server->players == UNKNOWN))
        return 0;
    if (list->has_room && (server->capacity == UNKNOWN || server->players >= server->capacity))
        return 0;
    if (list->length == 0)
        return 1;
    for (const char *name = server->name; *name; ++name) {
        unsigned offset = 0;
        while (offset < list->length && name[offset]
               && fold(name[offset]) == fold(list->query[offset]))
            ++offset;
        if (offset == list->length)
            return 1;
    }
    return 0;
}

static char *number(char *output, unsigned value)
{
    char reverse[5];
    unsigned length = 0;
    do {
        reverse[length++] = '0' + value % 10;
        value /= 10;
    } while (value);
    while (length)
        *output++ = reverse[--length];
    *output = 0;
    return output;
}

static void show_row(unsigned index, struct Server *server)
{
    struct Row *row = &list->rows[index];
    list->visible[index] = server;
    visible(row->panel, server != 0);
    if (!server)
        return;
    char text[16];
    const char *population_text = "-";
    if (server->capacity != UNKNOWN && server->players != UNKNOWN) {
        char *end = number(text, server->players);
        *end++ = '/';
        number(end, server->capacity);
        population_text = text;
    }
    caption(row->name, server->name);
    caption(row->players, population_text);
    if (server->ping == UNKNOWN) {
        caption(row->ping, "-");
    } else {
        char *end = number(text, server->ping);
        *end++ = ' ';
        *end++ = 'm';
        *end++ = 's';
        *end = 0;
        caption(row->ping, text);
    }
}

static void draw(void)
{
    unsigned matches_count = 0;
    struct Server *filtered[MAX_SERVERS];
    for (unsigned index = 0; index < list->count; ++index)
        if (matches(&servers[index]))
            filtered[matches_count++] = &servers[index];
    list->last_page = matches_count ? (matches_count - 1) / ROW_COUNT : 0;
    if (list->page > list->last_page)
        list->page = list->last_page;
    for (unsigned index = 0; index < ROW_COUNT; ++index) {
        unsigned slot = list->page * ROW_COUNT + index;
        show_row(index, slot < matches_count ? filtered[slot] : 0);
    }

    char search_caption[26];
    for (unsigned i = 0; i < list->length; ++i)
        search_caption[i] = list->query[i];
    search_caption[list->length] = list->focused ? '|' : 0;
    search_caption[list->length + 1] = 0;
    caption(list->search_text, list->length || list->focused ? search_caption : "Search by name");
    caption(list->population_text, list->has_players ? "Players: Online" : "Players: Any");
    caption(list->slots_text, list->has_room ? "Slots: Open" : "Slots: Any");
    caption(list->refresh_text, list->refresh_pending ? "Refreshing..." : "Refresh");
    visible(list->previous_button, list->page > 0);
    visible(list->next_button, list->page < list->last_page);
    char page_text[8] = "";
    if (list->last_page) {
        char *end = number(page_text, list->page + 1);
        *end++ = '/';
        number(end, list->last_page + 1);
    }
    caption(list->page_text, page_text);
}

static int reload(void)
{
    struct Server snapshot[MAX_SERVERS];
    int size = 0;
    int file = open_file("servers.dat", FILE_BINARY);
    if (file >= 0) {
        size = read_file(file, snapshot, sizeof snapshot);
        close_file(file);
    }
    if (size < 0 || size % sizeof(struct Server))
        size = 0;
    unsigned count = size / sizeof(struct Server);
    unsigned changed = count != list->count;
    for (unsigned i = 0; i < count; ++i) {
        snapshot[i].address[15] = 0;
        snapshot[i].name[31] = 0;
    }
    const unsigned char *data = (const unsigned char *)snapshot;
    unsigned char *stored = (unsigned char *)servers;
    for (int i = 0; i < size; ++i) {
        changed |= data[i] != stored[i];
        stored[i] = data[i];
    }
    list->count = count;
    return changed;
}

static int refresh_marker(int flags)
{
    int file = open_file("servers.refresh", FILE_BINARY | flags, 0x180);
    if (file < 0)
        return 0;
    close_file(file);
    return 1;
}

static void show_directory(void)
{
    list->host_panel = 0;
    host_panel_show(0);
    visible(list->root, 1);
    list->focused = 0;
    list->refresh_pending = refresh_marker(0);
    reload();
    draw();
}

void directory_open(void)
{
    initialize();
    show_directory();
    browser_overlay(1);
}

void directory_close(void)
{
    browser_overlay(0);
}

void directory_tick(void)
{
    unsigned (__attribute__((stdcall)) *get_tick_count)(void) = *(void **)0x508064;
    unsigned now = get_tick_count();
    if (now - list->last_poll >= (list->refresh_pending || list->host_panel ? 250u : 1250u)) {
        list->last_poll = now;
        if (list->host_panel) {
            host_panel_poll();
            return;
        }
        unsigned done = list->refresh_pending && !refresh_marker(0);
        if (done)
            list->refresh_pending = 0;
        if (reload() || done)
            draw();
    }
}

int hit(struct Rect rect, int x, int y)
{
    return x >= rect.left && x < rect.left + rect.width
        && y >= rect.top && y < rect.top + rect.height;
}

unsigned directory_click(float cursor_x, float cursor_y)
{
    int x = cursor_x * 1000, y = cursor_y * 1000;
    if (list->host_panel) {
        unsigned action = host_panel_click(x, y);
        if (action == BACK) {
            show_directory();
            return 0;
        }
        return action;
    }
    if (hit(back, x, y))
        return BACK;
    if (hit(direct, x, y))
        return DIRECT;
    if (hit(hosting, x, y)) {
        list->host_panel = 1;
        visible(list->root, 0);
        host_panel_show(1);
        return 0;
    }
    for (unsigned index = 0; index < ROW_COUNT; ++index) {
        struct Rect button = join;
        button.top += index * ROW_STRIDE;
        struct Server *server = list->visible[index];
        if (server && hit(button, x, y))
            return (unsigned)server;
    }
    list->focused = hit(search, x, y);
    if (hit(refresh, x, y)) {
        if (!list->refresh_pending)
            list->refresh_pending = refresh_marker(FILE_CREATE | FILE_EXCLUSIVE | FILE_WRITE);
    } else if (hit(population, x, y)) {
        list->has_players ^= 1;
        list->page = 0;
    } else if (hit(slots, x, y)) {
        list->has_room ^= 1;
        list->page = 0;
    } else if (hit(previous, x, y) && list->page > 0) {
        --list->page;
    } else if (hit(next, x, y) && list->page < list->last_page) {
        ++list->page;
    }
    draw();
    return 0;
}

unsigned typed_character(unsigned key, unsigned text)
{
    static const char qwerty[] = "qwertyuiop";
    static const char home[] = "asdfghjkl";
    static const char bottom[] = "zxcvbnm";
    if (text < 32 || text > 126) {
        if (key >= 0x10 && key <= 0x19) text = qwerty[key - 0x10];
        if (key >= 0x1e && key <= 0x26) text = home[key - 0x1e];
        if (key >= 0x2c && key <= 0x32) text = bottom[key - 0x2c];
        if (key >= 0x02 && key <= 0x0b) text = key == 0x0b ? '0' : '1' + key - 0x02;
        if (key == 0x39) text = ' ';
        if (key == 0x0c) text = '-';
        if (key == 0x34) text = '.';
    }
    return text;
}

unsigned directory_key(unsigned key, unsigned text)
{
    if (list->host_panel) {
        if (host_panel_key(key, text) == BACK)
            show_directory();
        return 0;
    }
    if (key == 0x01 && !list->focused)
        return BACK;
    if (!list->focused)
        return 0;
    if (key == 0x01 || key == 0x1c || key == 0x9c) {
        list->focused = 0;
    } else if (key == 0x0e && list->length) {
        list->query[--list->length] = 0;
        list->page = 0;
    } else {
        text = typed_character(key, text);
        if (text < 32 || text > 126 || list->length == sizeof(list->query) - 1)
            return 0;
        list->query[list->length++] = text;
        list->page = 0;
    }
    draw();
    return 0;
}
