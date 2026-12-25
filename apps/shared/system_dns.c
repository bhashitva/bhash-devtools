/* Only the system resolver and Linux process startup cross the native ABI.
 * BhashOpenSSL's TCP endpoint stores a network-order address, followed by a
 * native uint16_t port, a family marker (4 or 6), and an IPv6 scope ID.
 */
#include <stddef.h>
#include <stdint.h>
#ifdef _WIN32
#include <winsock2.h>
#include <ws2tcpip.h>
#else
#include <netdb.h>
#include <netinet/in.h>

extern int64_t bhash_cli_main(int64_t argc, uintptr_t argv);

int main(int argc, char **argv) {
    return (int)bhash_cli_main(argc, (uintptr_t)argv);
}
#endif

struct endpoint {
    uint8_t address[16];
    uint16_t port;
    uint16_t family;
    uint32_t scope;
};

_Static_assert(sizeof(struct endpoint) == 24, "BhashOpenSSL TCP endpoint layout");

static int copy_address(struct endpoint *out, const struct sockaddr *addr, size_t length) {
    const uint8_t *bytes;
    unsigned size;
    if (addr->sa_family == AF_INET && length >= sizeof(struct sockaddr_in)) {
        const struct sockaddr_in *ipv4 = (const struct sockaddr_in *)addr;
        bytes = (const uint8_t *)&ipv4->sin_addr;
        size = 4;
        out->family = 4;
        out->scope = 0;
    } else if (addr->sa_family == AF_INET6 && length >= sizeof(struct sockaddr_in6)) {
        const struct sockaddr_in6 *ipv6 = (const struct sockaddr_in6 *)addr;
        bytes = (const uint8_t *)&ipv6->sin6_addr;
        size = 16;
        out->family = 6;
        out->scope = ipv6->sin6_scope_id;
    } else {
        return 0;
    }
    for (unsigned i = 0; i < size; ++i) out->address[i] = bytes[i];
    return 1;
}

int64_t bhash_system_resolve(uintptr_t host, int64_t port, uintptr_t dest, int64_t capacity) {
    const char *name = (const char *)host;
    struct endpoint *endpoints = (struct endpoint *)dest;
    int64_t count = 0;
#ifdef _WIN32
    /* Bhash has already checked the ASCII DNS name and its 253-byte limit. */
    WCHAR wide[254];
    unsigned i = 0;
    while (i < 253 && name[i]) {
        wide[i] = (WCHAR)name[i];
        ++i;
    }
    wide[i] = 0;
    ADDRINFOW hints = {0};
    ADDRINFOW *result = NULL;
    hints.ai_socktype = SOCK_STREAM;
    hints.ai_protocol = IPPROTO_TCP;
    WSADATA sockets;
    if (WSAStartup(MAKEWORD(2, 2), &sockets) != 0) return 0;
    if (GetAddrInfoW(wide, NULL, &hints, &result) != 0) {
        WSACleanup();
        return 0;
    }
    for (const ADDRINFOW *item = result; item && count < capacity; item = item->ai_next) {
#else
    struct addrinfo hints = {0};
    struct addrinfo *result = NULL;
    hints.ai_socktype = SOCK_STREAM;
    hints.ai_protocol = IPPROTO_TCP;
    if (getaddrinfo(name, NULL, &hints, &result) != 0) return 0;
    for (const struct addrinfo *item = result; item && count < capacity; item = item->ai_next) {
#endif
        if (item->ai_addr && copy_address(&endpoints[count], item->ai_addr, item->ai_addrlen)) {
            endpoints[count].port = (uint16_t)port;
            ++count;
        }
    }
#ifdef _WIN32
    FreeAddrInfoW(result);
    WSACleanup();
#else
    freeaddrinfo(result);
#endif
    return count;
}
