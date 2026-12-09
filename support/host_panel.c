/* Host setup and lifecycle controls in the Play overlay. */

#include "browser_ui.h"
#include "host_layout.h"

enum { IDLE, STARTING, RUNNING, STOPPING, ERROR };
enum { NO_FIELD, NAME, BIND, PUBLIC };
enum { START = 1, STOP = 2, BACK = 1 };

struct HostRequest {
    char command;
    char publish;
    char name[30];
    char bind[16];
    char public_ip[16];
};
struct Route {
    char address[16];
    unsigned short login_port, world_port;
    char reserved[12];
};
struct HostStatus {
    unsigned state;
    struct Route local;
    char message[80], share[80];
};
_Static_assert(sizeof(struct HostRequest) == 64, "host request size");
_Static_assert(sizeof(struct HostStatus) == 196, "host status size");

struct HostPanel {
    struct HostRequest request;
    struct HostStatus status;
    unsigned pending, focus;
    unsigned lengths[3];
    void *root, *fields[3], *publish_text, *start_button, *start_text, *join_button;
    void *status_text, *local_text, *share_text;
};
_Static_assert(sizeof(struct HostPanel) <= 0x500, "host UI data fits reserved memory");
static struct HostPanel * const host = (struct HostPanel *)0x54cb00;
static const char command_file[] = "host.request";

static void initialize(void)
{
    if (host->root)
        return;
    host->root = overlay_element("ServerList/HostSurface");
    host->fields[0] = overlay_element("ServerList/HostNameText");
    host->fields[1] = overlay_element("ServerList/HostBindText");
    host->fields[2] = overlay_element("ServerList/HostPublicText");
    host->publish_text = overlay_element("ServerList/HostPublishText");
    host->start_button = overlay_element("ServerList/HostStart");
    host->start_text = overlay_element("ServerList/HostStartText");
    host->join_button = overlay_element("ServerList/HostJoin");
    host->status_text = overlay_element("ServerList/HostStatus");
    host->local_text = overlay_element("ServerList/HostLocal");
    host->share_text = overlay_element("ServerList/HostShare");
}

static void field_caption(unsigned field, const char *input, const char *placeholder)
{
    if (host->focus != field) {
        caption(host->fields[field - 1], *input ? input : placeholder);
        return;
    }
    char text[32];
    unsigned length = host->lengths[field - 1];
    for (unsigned index = 0; index < length; ++index)
        text[index] = input[index];
    text[length] = '|';
    text[length + 1] = 0;
    caption(host->fields[field - 1], text);
}

static void draw(void)
{
    unsigned state = host->status.state;
    field_caption(NAME, host->request.name, "My World");
    field_caption(BIND, host->request.bind, "127.0.0.1 (this PC)");
    field_caption(PUBLIC, host->request.public_ip, "Use the local or listed address");
    caption(host->publish_text, host->request.publish ? "Publish: On" : "Publish: Off");
    visible(host->start_button, state != STARTING && state != STOPPING);
    visible(host->join_button, state == RUNNING);
    caption(host->start_text, state == RUNNING ? "Stop Server" : "Start Server");
    const char *message = host->status.message;
    if (host->pending == START)
        message = "Starting server...";
    if (host->pending == STOP)
        message = "Stopping server...";
    caption(host->status_text, *message ? message : "Server is stopped");
    char local[26] = "Join locally at ";
    const char *address = host->status.local.address;
    char endpoint[40];
    unsigned length = 0;
    while (local[length]) {
        endpoint[length] = local[length];
        ++length;
    }
    while (*address)
        endpoint[length++] = *address++;
    endpoint[length] = 0;
    caption(host->local_text, state == RUNNING ? endpoint : "");
    caption(host->share_text, state == RUNNING ? host->status.share : "");
}

static int reload(void)
{
    if (host->pending) {
        int request = open_file(command_file, FILE_BINARY);
        if (request >= 0) {
            close_file(request);
            return 0;
        }
        host->pending = 0;
    }
    int file = open_file("host.status", FILE_BINARY);
    if (file < 0)
        return 0;
    struct HostStatus snapshot;
    int size = read_file(file, &snapshot, sizeof snapshot);
    close_file(file);
    if (size != sizeof snapshot || snapshot.state > ERROR)
        return 0;
    snapshot.local.address[15] = 0;
    snapshot.message[79] = snapshot.share[79] = 0;
    const unsigned char *next = (const unsigned char *)&snapshot;
    unsigned char *current = (unsigned char *)&host->status;
    unsigned changed = 0;
    for (unsigned i = 0; i < sizeof snapshot; ++i) {
        changed |= current[i] != next[i];
        current[i] = next[i];
    }
    return changed;
}

void host_panel_show(int show)
{
    initialize();
    host->focus = NO_FIELD;
    if (show) {
        reload();
        draw();
    }
    visible(host->root, show);
}

void host_panel_poll(void)
{
    if (reload())
        draw();
}

static void send_command(unsigned action)
{
    int (*write_file)(int, const void *, unsigned) = *(void **)0x5082b8;
    int (*remove_file)(const char *) = *(void **)0x508270;
    int file = open_file(command_file, FILE_BINARY | FILE_CREATE | FILE_EXCLUSIVE | FILE_WRITE, 0x180);
    if (file < 0)
        return;
    host->request.command = action;
    int written = write_file(file, &host->request, sizeof host->request);
    close_file(file);
    if (written != sizeof host->request) {
        remove_file(command_file);
        return;
    }
    host->pending = action;
    host->status.state = action == START ? STARTING : STOPPING;
}

unsigned host_panel_click(int x, int y)
{
    unsigned state = host->status.state;
    if (hit(hostback, x, y))
        return BACK;
    if (state == RUNNING) {
        if (hit(hostjoin, x, y))
            return (unsigned)&host->status.local;
        if (hit(hoststart, x, y))
            send_command(STOP);
    }
    if (state == IDLE || state == ERROR) {
        host->focus = NO_FIELD;
        if (hit(hostname, x, y))
            host->focus = NAME;
        else if (hit(hostbind, x, y))
            host->focus = BIND;
        else if (hit(hostpublic, x, y))
            host->focus = PUBLIC;
        else if (hit(hostpublish, x, y))
            host->request.publish ^= 1;
        else if (hit(hoststart, x, y))
            send_command(START);
    }
    draw();
    return 0;
}

unsigned host_panel_key(unsigned key, unsigned text)
{
    unsigned field = host->focus;
    if (field == NO_FIELD)
        return key == 0x01 ? BACK : 0;
    if (key == 0x01 || key == 0x1c || key == 0x9c || key == 0x0f) {
        host->focus = NO_FIELD;
    } else {
        char *value = field == NAME ? host->request.name
                    : field == BIND ? host->request.bind : host->request.public_ip;
        unsigned *length = &host->lengths[field - 1];
        if (key == 0x0e && *length) {
            value[--*length] = 0;
        } else {
            unsigned character = typed_character(key, text);
            unsigned limit = field == NAME ? 29 : 15;
            if (character >= 32 && character <= 126 && *length < limit
                && (field == NAME || character == '.' || (character >= '0' && character <= '9'))) {
                value[(*length)++] = character;
                value[*length] = 0;
            }
        }
    }
    draw();
    return 0;
}
