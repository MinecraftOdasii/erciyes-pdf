#!/bin/bash
# Pardus / Debian tabanlı sistemler için .deb paketi üretir.
# Kullanım: ./build_deb.sh
set -e
cd "$(dirname "$0")/../.."
VERSION=1.0.0
PKG=erciyes-pdf_${VERSION}_all
BUILD=build/$PKG
rm -rf build && mkdir -p $BUILD/DEBIAN

install -d $BUILD/usr/lib/erciyes-pdf/assets $BUILD/usr/bin \
           $BUILD/usr/share/applications
cp app/main.py $BUILD/usr/lib/erciyes-pdf/
cp app/assets/erciyes-pdf.png $BUILD/usr/lib/erciyes-pdf/assets/
cp packaging/linux/erciyes-pdf $BUILD/usr/bin/erciyes-pdf
cp packaging/linux/erciyes-pdf.desktop $BUILD/usr/share/applications/
for s in 16 32 48 64 128 256; do
  install -d $BUILD/usr/share/icons/hicolor/${s}x${s}/apps
  cp app/assets/erciyes-pdf-$s.png $BUILD/usr/share/icons/hicolor/${s}x${s}/apps/erciyes-pdf.png
done
chmod 755 $BUILD/usr/bin/erciyes-pdf

cat > $BUILD/DEBIAN/control <<CTRL
Package: erciyes-pdf
Version: ${VERSION}
Section: office
Priority: optional
Architecture: all
Maintainer: Erciyes <info@example.com>
Depends: python3, python3-pyside6.qtwidgets, python3-pyside6.qtgui, python3-pymupdf
Description: Erciyes PDF - dokunmatik akıllı tahtalar için PDF görüntüleyici
 Dokunmatik ekranda iki parmakla sorunsuz kaydırma, sağda sayfa önizlemeleri
 ve düzenleme modunda basit metin ekleme özellikleri sunar.
CTRL

cat > $BUILD/DEBIAN/postinst <<'POST'
#!/bin/sh
set -e
update-desktop-database -q /usr/share/applications 2>/dev/null || true
gtk-update-icon-cache -q -t /usr/share/icons/hicolor 2>/dev/null || true
exit 0
POST
chmod 755 $BUILD/DEBIAN/postinst

dpkg-deb --root-owner-group --build $BUILD build/$PKG.deb
echo "Oluşturuldu: build/$PKG.deb"
