# Erciyes PDF

Dokunmatik akıllı tahtalar için PDF görüntüleyici (Windows ve Pardus).

## Özellikler
- Tek veya iki parmakla kaydırma; görüntüleme modunda hiçbir değişiklik yapılmaz.
- Uzun basınca büyüteç veya sağ tık menüsü açılmaz.
- Sağda sayfa küçük resimleri (önizleme), tıklayınca ilgili sayfaya gider.
- Sağ üstteki "Düzenleme Modu" açılınca üstte düzenleme paneli gelir:
  sayfaya dokunarak metin ekleme, yazı boyutu, renk, geri al, kaydet.
- "Birlikte Aç" listesinde Erciyes PDF görünür.

## Pardus / Linux kurulumu
    cd packaging/linux && ./build_deb.sh
    sudo apt install ./build/erciyes-pdf_1.0.0_all.deb

Paket adları sürümünüzde farklıysa bağımlılıkları pip ile kurabilirsiniz:
    pip3 install --break-system-packages PySide6 PyMuPDF

## Windows kurulumu
1. Python 3.10+ kurun.
2. `packaging\windows\build_exe.bat` çalıştırın (dist\ErciyesPDF.exe oluşur).
3. Inno Setup 6 ile `packaging\windows\installer.iss` dosyasını derleyin.
   Çıktı: dist\ErciyesPDF-Kurulum-1.0.0.exe

## Test
Ekransız testler app/ klasöründeki kodla yapılmıştır (açma, kaydırma, küçük resimler,
metin ekleme, geri alma, kaydetme). Gerçek akıllı tahta üzerinde dokunma davranışı
kullanıcı tarafında ayrıca denenmelidir.
