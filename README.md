# Saring

Agen penilai kelayakan lomba, hackathon, dan bug bounty — dibangun baru mulai
14 Desember 2026 untuk Fireworks Ultra-fast Buildathon (Track Indie, solo).

Paste link atau teks aturan → Saring mengekstrak fakta resmi (hadiah per tier,
deadline, syarat peserta), menilai kelayakan untuk profilmu, menandai gerbang
tersembunyi (fee, bond, KYC, hak/IP, batas wilayah), dan memberi checklist
langkah berikutnya.

## Arsitektur
Pipeline tiga tahap model open-weight lewat Fireworks Nexus:
1. **Extract** (model kecil) — fakta aturan dari teks halaman.
2. **Judge** (model besar) — verdict kelayakan + gerbang tersembunyi.
3. **Summarize** (model kecil) — ringkasan + checklist.

Tanpa API key, aplikasi jalan dalam mode demo deterministik agar UI dan
pipeline bisa diuji offline. Dengan `FIREWORKS_API_KEY`, tahap yang sama
memanggil Nexus dan mencatat model/token/latensi tiap run untuk bukti usage.

## Jalan lokal
```bash
python3 app.py            # http://127.0.0.1:8765
python3 -m unittest discover -s tests
FIREWORKS_API_KEY=... python3 app.py   # mode Nexus asli
```
