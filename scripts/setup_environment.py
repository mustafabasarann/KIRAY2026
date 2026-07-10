"""
KIRAY2026 - Platform Aware Setup Script
============================================================
Bu script, her platformda en iyi donanımı (GPU/CPU) otomatik seçerek
gerekli kütüphaneleri kurar.

Kullanım:
    python setup.py

macOS     : pip ile standart kurulum (MPS desteği otomatik)
Windows   : NVIDIA GPU varsa CUDA 12.1 torch kurulur, yoksa CPU
Linux     : NVIDIA GPU varsa CUDA 12.1 torch kurulur, yoksa CPU
"""

import subprocess
import sys
import platform
import importlib.util


def run(cmd, desc=""):
    print(f"\n{'='*60}")
    if desc:
        print(f"  {desc}")
    print(f"  Komut: {' '.join(cmd)}")
    print(f"{'='*60}")
    result = subprocess.run(cmd, check=False)
    if result.returncode != 0:
        print(f"[UYARI] Komut başarısız oldu (returncode={result.returncode})")
    return result.returncode == 0


def has_nvidia_gpu():
    """nvidia-smi ile NVIDIA GPU var mı kontrol et (yoksa çökmez)."""
    try:
        result = subprocess.run(
            ["nvidia-smi"], capture_output=True, text=True
        )
        return result.returncode == 0
    except (FileNotFoundError, OSError):
        # nvidia-smi PATH'te yok (GPU'suz Windows / macOS)
        return False


def is_cuda_available():
    """Sistemde NVIDIA CUDA desteği var mı kontrol et."""
    try:
        import torch
        return torch.cuda.is_available()
    except ImportError:
        # torch henüz kurulu değil, nvidia-smi ile kontrol et
        return has_nvidia_gpu()


def get_platform():
    system = platform.system()
    if system == "Darwin":
        return "macos"
    elif system == "Windows":
        return "windows"
    else:
        return "linux"


def main():
    plat = get_platform()
    py = sys.executable

    print(f"\n{'*'*60}")
    print(f"  KIRAY2026 Kurulum Scripti")
    print(f"  Platform   : {platform.system()} ({platform.machine()})")
    print(f"  Python     : {sys.version.split()[0]}")
    print(f"{'*'*60}\n")

    # 1. Ortak bağımlılıkları kur (torch hariç)
    common_packages = [
        "PySide6==6.10.1",
        "opencv-python==4.13.0.90",
        "ultralytics==8.4.7",
        "supervision==0.27.0",
        "pyserial==3.5",
        "numpy==2.2.6",
        "python-dotenv==1.0.1",
    ]
    run(
        [py, "-m", "pip", "install", "--upgrade", "pip"],
        "pip güncelleniyor"
    )
    run(
        [py, "-m", "pip", "install"] + common_packages,
        "Ortak bağımlılıklar kuruluyor"
    )

    # 2. Platform bazlı torch kurulumu
    if plat == "macos":
        print("\n[macOS] Standart torch kuruluyor (Apple Metal/MPS otomatik aktif)...")
        run(
            [py, "-m", "pip", "install", "torch==2.9.1", "torchvision==0.24.1"],
            "PyTorch (macOS / MPS) kuruluyor"
        )

    elif plat in ("windows", "linux"):
        print(f"\n[{plat.upper()}] NVIDIA GPU kontrolü yapılıyor...")

        if has_nvidia_gpu():
            # NOT: torch 2.9.1 için CUDA wheel'leri cu126 / cu128 olarak yayınlanır
            # (cu121 wheel'i torch 2.9.x için mevcut DEĞİLDİR).
            print("✅ NVIDIA GPU tespit edildi! CUDA 12.6 torch kuruluyor...")
            run(
                [
                    py, "-m", "pip", "install",
                    "torch==2.9.1", "torchvision==0.24.1",
                    "--index-url", "https://download.pytorch.org/whl/cu126"
                ],
                "PyTorch CUDA 12.6 kuruluyor"
            )
        else:
            print("⚠️  NVIDIA GPU bulunamadı. CPU sürümü kuruluyor (yavaş çalışabilir)...")
            run(
                [py, "-m", "pip", "install", "torch==2.9.1", "torchvision==0.24.1"],
                "PyTorch (CPU) kuruluyor"
            )

    # 3. Doğrulama
    print(f"\n{'='*60}")
    print("  Kurulum Doğrulaması")
    print(f"{'='*60}")
    try:
        import torch
        cuda_ok = torch.cuda.is_available()
        mps_ok  = getattr(torch.backends, "mps", None) and torch.backends.mps.is_available()

        print(f"  torch sürümü : {torch.__version__}")
        print(f"  CUDA          : {'✅ Aktif (' + torch.version.cuda + ')' if cuda_ok else '❌ Yok'}")
        print(f"  Apple MPS     : {'✅ Aktif' if mps_ok else '❌ Yok'}")

        if cuda_ok:
            print(f"  GPU Adı       : {torch.cuda.get_device_name(0)}")
        elif mps_ok:
            print(f"  GPU           : Apple Silicon (Metal)")
        else:
            print(f"  Kullanılan    : CPU")

    except Exception as e:
        print(f"  [HATA] Doğrulama sırasında hata: {e}")

    print(f"\n{'*'*60}")
    print("  Kurulum tamamlandı! Uygulamayı başlatmak için:")
    if plat == "windows":
        print("  run.bat   (veya: python -m src.app)")
    else:
        print("  make run  (veya: python3 -m src.app)")
    print(f"{'*'*60}\n")


if __name__ == "__main__":
    main()
