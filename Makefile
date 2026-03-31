# ============================================================
# KIRAY2026 - Makefile
# ============================================================

.PHONY: run setup test lint clean check-cameras help

# Varsayılan hedef
help:
	@echo "KIRAY2026 Komutları:"
	@echo "  make run            - Uygulamayı başlat"
	@echo "  make setup          - Bağımlılıkları kur (platform-aware)"
	@echo "  make test           - Testleri çalıştır"
	@echo "  make lint           - Kod kalitesi kontrolü"
	@echo "  make check-cameras  - Bağlı kameraları listele"
	@echo "  make clean          - Cache ve geçici dosyaları temizle"

# Ana uygulama
run:
	python -m src.app

# Platform-aware kurulum
setup:
	python scripts/setup_environment.py

# Testler
test:
	python -m pytest tests/ -v

# Linting
lint:
	python -m ruff check src/ tests/

# Kamera tanılama
check-cameras:
	python scripts/test_cameras.py

# Temizlik
clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -name "*.pyc" -delete 2>/dev/null || true
	rm -f config/botsort_generated.yaml
	@echo "Temizlik tamamlandı."
