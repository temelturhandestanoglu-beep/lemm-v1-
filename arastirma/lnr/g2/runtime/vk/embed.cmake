file(READ "${bin}.spv" bytes HEX)
string(REGEX REPLACE "(..)" "0x\\1," bytes "${bytes}")
file(WRITE "${bin}.inc" "alignas(4) static constexpr unsigned char ${name}[] = { ${bytes} };\n")
