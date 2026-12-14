# laporan-magang.md
# Laporan Magang: Scraper Naver Shopping di MrScraper

## Latar belakang
MrScraper adalah layanan web scraping. Tim saya diminta membuat scraper Naver Shopping (Korea Selatan) yang stabil,
karena versi lama sering terkena blokir dan hanya berhasil 62% dari request.

## Arsitektur
- Scraper ditulis dalam TypeScript (Node.js 20) dan berjalan di antrean job BullMQ dengan Redis.
- Setiap job memakai satu sesi HTTP. Sebelum mengambil data toko, scraper melakukan "warm-up": membuka halaman utama
toko agar cookie dan header terlihat seperti pengunjung biasa.
- Untuk mengingat toko yang sudah di-warm-up per sesi dipakai `WeakMap<Session, Set<string>>`. Alasannya: ketika
sesi selesai dan tidak direferensikan lagi, garbage collector otomatis menghapus datanya, jadi tidak ada memory leak
dan toko tidak pernah di-warm-up dua kali dalam sesi yang sama. Alternatif `Map` biasa ditolak karena harus
dibersihkan manual dan pernah menyebabkan memori naik sampai 1,8 GB pada job panjang.
- Proxy residensial Korea dipakai dengan rotasi setiap 40 request.

## Masalah HTTP 418
Sekitar 15% request mendapat HTTP 418. Penyebabnya dicari dengan cookie ablation test: menghapus cookie satu per satu
dan melihat mana yang memicu 418. Hasilnya: cookie `NNB` yang dibuat saat warm-up wajib ada; tanpa itu Naver
membalas 418. Setelah warm-up selalu menyimpan `NNB`, error 418 turun dari 15% menjadi 0,4%.

## Hasil
- Success rate naik dari 62% menjadi 97,8% (diukur pada 50.000 request selama 7 hari).
- Rata-rata waktu per halaman 1,9 detik (sebelumnya 3,4 detik).
- Biaya proxy turun 31% karena request yang gagal berkurang.

## Keterbatasan dan rencana
- Belum ada pengujian otomatis untuk perubahan struktur HTML Naver; rencananya memakai snapshot test.
- Kategori produk "Live Commerce" belum didukung.