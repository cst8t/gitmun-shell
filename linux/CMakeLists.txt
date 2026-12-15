cmake_minimum_required(VERSION 3.20)
project(gitmun-shell LANGUAGES NONE)

option(BUILD_CORE "Build and install the launcher and menu library" ON)
option(BUILD_KDE "Build and install the Dolphin plugin" ON)
option(BUILD_GNOME "Install the Nautilus extension" ON)
if(BUILD_KDE)
    enable_language(CXX)
endif()
include(GNUInstallDirs)
set(GITMUN_SHELL_KDE_PLUGIN_DIR "${CMAKE_INSTALL_LIBDIR}/qt6/plugins/kf6/kfileitemaction"
    CACHE PATH "Dolphin file item action plugin directory")
set(GITMUN_SHELL_LAUNCHER "${CMAKE_INSTALL_FULL_BINDIR}/gitmun-shell-core")
set(GITMUN_SHELL_LIBRARY "${CMAKE_INSTALL_FULL_LIBDIR}/gitmun-shell/libgitmun_shell_core.so")

if(BUILD_CORE)
    find_program(CARGO_EXECUTABLE cargo REQUIRED)
    set(CARGO_OUTPUT_DIR "${CMAKE_CURRENT_BINARY_DIR}/cargo")
    add_custom_target(gitmun-shell-core-build ALL
        COMMAND "${CMAKE_COMMAND}" -E env "CARGO_TARGET_DIR=${CARGO_OUTPUT_DIR}"
            "${CARGO_EXECUTABLE}" build --release --locked
            --manifest-path "${CMAKE_CURRENT_SOURCE_DIR}/../Cargo.toml"
            -p gitmun-shell-core -p gitmun-shell-launcher
        WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/.."
        VERBATIM)
    install(PROGRAMS "${CARGO_OUTPUT_DIR}/release/gitmun-shell-core"
        DESTINATION "${CMAKE_INSTALL_BINDIR}" COMPONENT core)
    install(FILES "${CARGO_OUTPUT_DIR}/release/libgitmun_shell_core.so"
        DESTINATION "${CMAKE_INSTALL_LIBDIR}/gitmun-shell" COMPONENT core)
    install(FILES gitmun-shell.png
        DESTINATION "${CMAKE_INSTALL_DATADIR}/icons/hicolor/32x32/apps" COMPONENT core)
endif()

if(BUILD_KDE)
    add_subdirectory(kde)
endif()

if(BUILD_GNOME)
    set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS gnome/gitmun.py)
    file(READ "${CMAKE_CURRENT_SOURCE_DIR}/gnome/gitmun.py" gnome_source)
    foreach(path_variable IN ITEMS GITMUN_SHELL_LAUNCHER GITMUN_SHELL_LIBRARY)
        string(REPLACE "\\" "\\\\" ${path_variable}_PY "${${path_variable}}")
        string(REPLACE "\"" "\\\"" ${path_variable}_PY "${${path_variable}_PY}")
    endforeach()
    string(REGEX REPLACE "\nLAUNCHER = [^\n]+" "\nLAUNCHER = \"${GITMUN_SHELL_LAUNCHER_PY}\"" gnome_source "${gnome_source}")
    string(REGEX REPLACE "\nLIBRARY = [^\n]+" "\nLIBRARY = Path(\"${GITMUN_SHELL_LIBRARY_PY}\")" gnome_source "${gnome_source}")
    file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/gitmun.py" "${gnome_source}")
    install(FILES "${CMAKE_CURRENT_BINARY_DIR}/gitmun.py"
        DESTINATION "${CMAKE_INSTALL_DATADIR}/nautilus-python/extensions" COMPONENT gnome)
endif()
