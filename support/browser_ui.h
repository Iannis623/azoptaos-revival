/* Ogre and the game's Windows CRT imports shared by the two Play panels. */

struct Rect { int left, top, width, height; };

enum { FILE_BINARY = 0x8000, FILE_CREATE = 0x0100, FILE_EXCLUSIVE = 0x0400, FILE_WRITE = 1 };
#define open_file (*(int (**)(const char *, int, ...))0x5082f0)
#define close_file (*(int (**)(int))0x5082ec)
#define read_file (*(int (**)(int, void *, unsigned))0x5082c0)

extern void *overlay_element(const char *name);
extern void caption(void *element, const char *text);

void visible(void *element, int show);
int hit(struct Rect rect, int x, int y);
unsigned typed_character(unsigned key, unsigned text);

void host_panel_show(int show);
void host_panel_poll(void);
unsigned host_panel_click(int x, int y);
unsigned host_panel_key(unsigned key, unsigned text);
