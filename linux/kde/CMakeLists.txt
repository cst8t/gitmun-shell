cmake_minimum_required(VERSION 3.20)
project(gitmunmenu LANGUAGES CXX)
set(CMAKE_AUTOMOC ON)
set(CMAKE_CXX_STANDARD 17)
find_package(Qt6 REQUIRED COMPONENTS Widgets)
find_package(KF6KIO REQUIRED)
find_package(KF6CoreAddons REQUIRED)
add_library(gitmunmenu MODULE gitmun.cpp)
set_target_properties(gitmunmenu PROPERTIES PREFIX "")
target_link_libraries(gitmunmenu PRIVATE KF6::KIOWidgets KF6::CoreAddons Qt6::Widgets)

if(DEFINED GITMUN_SHELL_LAUNCHER AND DEFINED GITMUN_SHELL_LIBRARY)
    target_compile_definitions(gitmunmenu PRIVATE
        GITMUN_SHELL_LAUNCHER="${GITMUN_SHELL_LAUNCHER}"
        GITMUN_SHELL_LIBRARY="${GITMUN_SHELL_LIBRARY}")
    install(TARGETS gitmunmenu LIBRARY DESTINATION "${GITMUN_SHELL_KDE_PLUGIN_DIR}" COMPONENT kde)
endif()

add_executable(menu-check EXCLUDE_FROM_ALL menu-check.cpp)
target_link_libraries(menu-check PRIVATE KF6::KIOWidgets KF6::CoreAddons Qt6::Widgets)
