%if 0%{?suse_version} == 1500
%bcond_with kde
%else
%bcond_without kde
%endif
%bcond_without gnome

Name:           gitmun-shell
Version:        0.1.0
Release:        1%{?dist}
Summary:        File manager integration for Gitmun
License:        GPL-3.0-only
URL:            https://github.com/cst8t/gitmun-shell
Source0:        %{name}-%{version}.tar.xz
Source1:        vendor.tar.xz
BuildRequires:  cargo >= 1.89
BuildRequires:  rust >= 1.89
BuildRequires:  cmake
BuildRequires:  hicolor-icon-theme
BuildRequires:  make
%if %{with kde}
BuildRequires:  gcc-c++
BuildRequires:  cmake(Qt6Widgets)
BuildRequires:  cmake(KF6KIO)
BuildRequires:  cmake(KF6CoreAddons)
%if 0%{?fedora}
BuildRequires:  fedora-logos
BuildRequires:  pinentry-qt
%endif
%endif

%description
Optional file manager integrations for Gitmun.

%package core
Summary:        Shared launcher and menu library for Gitmun Shell
Suggests:       gitmun
%if 0%{?suse_version}
Requires:       libnotify-tools
%else
Requires:       /usr/bin/notify-send
%endif

%description core
Shared launcher and menu library for the Gitmun Shell desktop integrations.

%if %{with kde}
%package kde
Summary:        Dolphin integration for Gitmun
Requires:       %{name}-core%{?_isa} = %{version}-%{release}
Requires:       dolphin

%description kde
Gitmun actions for the Dolphin file manager.
%endif

%if %{with gnome}
%package gnome
Summary:        Nautilus integration for Gitmun
Requires:       %{name}-core%{?_isa} = %{version}-%{release}
Requires:       nautilus
%if 0%{?suse_version}
Requires:       python3-nautilus
%else
Requires:       nautilus-python
%endif

%description gnome
Gitmun actions for the Nautilus file manager.
%endif

%prep
%setup -q
tar -xJf %{SOURCE1}

%build
export CARGO_NET_OFFLINE=true
cmake -S linux -B build -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=%{_prefix} \
    -DCMAKE_INSTALL_LIBDIR=%{_libdir} -DBUILD_KDE=%{with kde} -DBUILD_GNOME=%{with gnome}
cmake --build build --parallel %{_smp_build_ncpus}

%install
DESTDIR=%{buildroot} cmake --install build

%files core
%license LICENSE
%doc README.md
%{_bindir}/gitmun-shell-core
%dir %{_libdir}/gitmun-shell
%{_libdir}/gitmun-shell/libgitmun_shell_core.so
%{_datadir}/icons/hicolor/32x32/apps/gitmun-shell.png

%if %{with kde}
%files kde
%dir %{_libdir}/qt6/plugins/kf6/kfileitemaction
%{_libdir}/qt6/plugins/kf6/kfileitemaction/gitmunmenu.so
%endif

%if %{with gnome}
%files gnome
%dir %{_datadir}/nautilus-python
%dir %{_datadir}/nautilus-python/extensions
%{_datadir}/nautilus-python/extensions/gitmun.py
%endif
