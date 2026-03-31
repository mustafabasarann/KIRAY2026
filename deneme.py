import torch
print("CUDA Mevcut mu?:", torch.cuda.is_available())
print("Cihaz Sayısı:", torch.cuda.device_count())