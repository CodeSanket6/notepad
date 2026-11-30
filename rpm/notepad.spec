# Fedora package for Windows 11 Fluent Notepad (GTK4 / Libadwaita)
# Build: ./rpm/build-rpm.sh

%global app_id io.github.CodeSanket6.notepad
# Prefer system python3 macros when python-rpm-macros is installed; else detect.
%{!?python3_version:%global python3_version %(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])')}
%{!?python3_sitelib:%global python3_sitelib %{_prefix}/lib/python%{python3_version}/site-packages}

Name:           notepad
Version:        11.2607.14.0
Release:        1%{?dist}
Summary:        Windows 11 Fluent text editor for Linux

License:        MIT
URL:            https://github.com/CodeSanket6/notepad
Source0:        %{name}-%{version}.tar.gz

BuildArch:      noarch

BuildRequires:  meson
BuildRequires:  ninja-build
BuildRequires:  python3
BuildRequires:  desktop-file-utils
BuildRequires:  gtk4

Requires:       python3 >= 3.11
Requires:       python3-gobject
Requires:       gtk4
Requires:       libadwaita
Requires:       gtksourceview5

%description
A modern Linux text editor inspired by Windows 11 Fluent Notepad.
Built with GTK 4, Libadwaita, and GtkSourceView 5. Includes multi-tab
editing, find/replace, go-to-line, Fluent theming, persistent tabs,
and a customizable application icon.

%prep
%autosetup -n %{name}-%{version}

%build
# Explicit meson invocation (works without system meson RPM macros)
rm -rf _rpmbuild
meson setup _rpmbuild \
  --buildtype=plain \
  --prefix=%{_prefix} \
  --libdir=%{_libdir} \
  --bindir=%{_bindir} \
  --datadir=%{_datadir} \
  --sysconfdir=%{_sysconfdir} \
  --localstatedir=%{_localstatedir} \
  --wrap-mode=nodownload
meson compile -C _rpmbuild -j%{?_smp_build_ncpus}%{!?_smp_build_ncpus:1}

%install
rm -rf %{buildroot}
DESTDIR=%{buildroot} meson install -C _rpmbuild --no-rebuild

# Drop byte-compiled files; import-time / brp handling is fine for a pure-Python app
find %{buildroot} -type d -name '__pycache__' -exec rm -rf {} + 2>/dev/null || true
find %{buildroot} -name '*.pyc' -delete 2>/dev/null || true

desktop-file-validate %{buildroot}%{_datadir}/applications/%{app_id}.desktop

%check
# Optional AppStream check when tools are present
if command -v appstream-util >/dev/null 2>&1; then
  appstream-util validate-relax --nonet \
    %{buildroot}%{_datadir}/metainfo/%{app_id}.metainfo.xml
elif command -v appstreamcli >/dev/null 2>&1; then
  appstreamcli validate --no-net \
    %{buildroot}%{_datadir}/metainfo/%{app_id}.metainfo.xml || true
fi

%post
/bin/touch --no-create %{_datadir}/icons/hicolor &>/dev/null || :
/usr/bin/update-desktop-database %{_datadir}/applications &>/dev/null || :

%postun
/bin/touch --no-create %{_datadir}/icons/hicolor &>/dev/null || :
/usr/bin/update-desktop-database %{_datadir}/applications &>/dev/null || :

%posttrans
gtk4-update-icon-cache -q %{_datadir}/icons/hicolor 2>/dev/null || \
  gtk-update-icon-cache -q %{_datadir}/icons/hicolor 2>/dev/null || :

%files
%license LICENSE
%doc README.md
%{_bindir}/notepad
%{python3_sitelib}/notepad/
%{_datadir}/applications/%{app_id}.desktop
%{_datadir}/metainfo/%{app_id}.metainfo.xml
%{_datadir}/icons/hicolor/*/apps/%{app_id}.png
%{_datadir}/notepad/

%changelog
* Mon Nov 30 2026 Notepad Packager <notepad@localhost> - 11.2607.14.0-1
- Initial Fedora RPM: desktop entry, hicolor icons, launcher, GTK4 stack Requires
- Includes persistent tabs and custom app icon support
