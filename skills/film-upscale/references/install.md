# Installing Real-ESRGAN ncnn-vulkan

The portable build runs on any GPU with Vulkan (NVIDIA, AMD, Intel) without Python or CUDA.

1. Download the release archive for the platform from the Real-ESRGAN project's GitHub releases
   (`realesrgan-ncnn-vulkan-<version>-<windows|ubuntu|macos>.zip`).
2. Unpack it to a folder of its own. It contains the executable and a `models/` folder with
   `realesrgan-x4plus` (photos, the default) and `realesrgan-x4plus-anime` (drawn content).
3. Put the executable's absolute path into `project.json` as `upscale.esrgan`.

Check it with `realesrgan-ncnn-vulkan -h`. On macOS, the downloaded binary may need to be allowed in the security
settings first. Running out of GPU memory shows as an error or black frames: add `-t 256` (smaller tiles) to the
call in `upscale.py`.
