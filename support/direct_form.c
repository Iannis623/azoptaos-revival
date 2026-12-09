/* Freestanding helpers for the native OIS keyboard hook. */

struct DirectForm {
    unsigned step;
    unsigned length;
    char reserved[8];
    char address[16];
    unsigned short login_port;
    unsigned short world_port;
    char record_padding[44];
    char input[16];
};

static struct DirectForm * const form = (struct DirectForm *)0x54c820;

enum { ADDRESS = 1, LOGIN_PORT, WORLD_PORT };

static void clear_input(void)
{
    form->length = 0;
    form->input[0] = 0;
}

void begin_direct(void)
{
    form->step = ADDRESS;
    clear_input();
}

static int valid_address(const char *text)
{
    unsigned address = 0;
    unsigned parts = 0;
    for (parts = 0; parts < 4; ++parts) {
        const char *start = text;
        unsigned value = 0;
        while (*text >= '0' && *text <= '9') {
            value = value * 10 + (*text++ - '0');
            if (value > 255 || (text - start > 1 && *start == '0'))
                return 0;
        }
        if (text == start || *text != (parts == 3 ? '\0' : '.'))
            return 0;
        address = (address << 8) | value;
        ++text;
    }
    return address != 0 && (address >> 24) < 224;
}

unsigned advance_direct(void)
{
    if (form->step == ADDRESS) {
        unsigned i;
        if (!valid_address(form->input))
            return 0;
        for (i = 0; i < sizeof(form->address); ++i)
            form->address[i] = i < form->length ? form->input[i] : 0;
    } else {
        unsigned port = 0;
        const char *digit;
        for (digit = form->input; *digit; ++digit)
            port = port * 10 + (*digit - '0');
        if (port == 0 || port > 65535)
            return 0;
        if (form->step == WORLD_PORT) {
            if (port == form->login_port)
                return 0;
            form->world_port = port;
            return 2;
        }
        form->login_port = port;
    }
    ++form->step;
    clear_input();
    return 1;
}

unsigned edit_direct(unsigned key)
{
    static const char keypad[] = "789-456+1230.";
    char value = 0;
    if (key == 0x01)
        return 2;  /* Escape */
    if (key == 0x0e && form->length) {
        form->input[--form->length] = 0;
        return 1;
    }
    if ((key == 0x0f || key == 0x1c || key == 0x9c) && form->step < WORLD_PORT)
        return advance_direct();
    if (key >= 0x02 && key <= 0x0b)
        value = key == 0x0b ? '0' : '1' + (key - 0x02);
    if (key >= 0x47 && key <= 0x53)
        value = keypad[key - 0x47];
    if (key == 0x34)
        value = '.';
    const unsigned limit = form->step == ADDRESS ? 15 : 5;
    if (form->length >= limit || !((value >= '0' && value <= '9')
                                  || (form->step == ADDRESS && value == '.')))
        return 0;
    form->input[form->length++] = value;
    form->input[form->length] = 0;
    return 1;
}
