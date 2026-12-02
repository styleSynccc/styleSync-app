# StyleSync concept film

90 seconds · 1920 × 1080 · 16:9 · 60 fps · 5,400 frames · silent MP4

The single HTML page runs offline with the included `assets/` folder. It uses CSS perspective and transforms for the phone, with 2D photographs on the display. All scene states are set by `window.renderFrame(t)`. The source includes one contact sheet with seven labelled representative frames and a second sheet for transition checks.

## Render

Requirements for the standard path are Node.js, Playwright Core, headless Chromium, and FFmpeg with libx264. With `render.mjs` and `assets/` beside `stylesync.html`, install Playwright Core and its Chromium through your normal package manager setup:

```powershell
npm install --no-save playwright-core
npx playwright-core install chromium
node render.mjs --preview
node render.mjs
```

To use existing installations, set `STYLESYNC_PLAYWRIGHT` to a Playwright Core module directory, `STYLESYNC_CHROMIUM` to a headless Chromium executable, and `STYLESYNC_FFMPEG` to an FFmpeg executable. The standard render pipes JPEG images straight to this command:

```text
ffmpeg -hide_banner -loglevel warning -y -f image2pipe -framerate 60 -vcodec mjpeg -i pipe:0 -frames:v 5400 -an -c:v libx264 -crf 16 -preset fast -pix_fmt yuv420p -movflags +faststart StyleSync-Concept-Film.mp4
```

### Exact path used for this delivery

The installed FFmpeg CLI did not expose libx264. Playwright streamed the 5,400 captures to the included Python bridge, which called the installed FFmpeg 7 libavcodec DLL with libx264, CRF 16, yuv420p, fast preset, a 1/60 time base, 120-frame GOP, and zero B-frames. The bridge passed the encoded H.264 bytestream to the installed FFmpeg CLI to write the faststart MP4. No video editor was used.

The fallback requires 64-bit Python with NumPy and OpenCV and FFmpeg 7 DLLs that expose libx264. Set `STYLESYNC_PYTHON` to that Python executable and `STYLESYNC_FFMPEG_DLL` to the DLL directory if different from the script's Windows default. Run `node render.mjs --ffmpeg-libraries`. The exact mux command used, shown with package-relative paths, was:

```text
ffmpeg.exe -hide_banner -loglevel warning -y -r 60 -f h264 -i work/frames.h264 -map 0:v:0 -an -c:v copy -movflags +faststart StyleSync-Concept-Film.mp4
```

For verification on a machine with ffprobe:

```text
ffprobe -v error -count_frames -show_entries stream=codec_name,codec_type,pix_fmt,width,height,avg_frame_rate,nb_read_frames:format=duration -of json StyleSync-Concept-Film.mp4
```

The delivery was verified independently with FFmpeg decoding and direct MP4 sample and timing tables. The included `verify.py` also reads selected frames through OpenCV.

## Sources and visual approximations

No fonts or artwork were downloaded for the film. Roboto came from the locally installed Flutter SDK's Material fonts. The included files are `roboto-regular.ttf`, `roboto-medium.ttf`, `roboto-bold.ttf`, and `roboto_license.txt`. Reference for the local runtime API bridge only: https://ffmpeg.org/doxygen/7.1/codec__par_8h_source.html, https://ffmpeg.org/doxygen/7.1/frame_8h_source.html and https://ffmpeg.org/doxygen/7.1/packet_8h_source.html.

All supplied artwork came from `apps/mobile_app/assets/images/`.

| Supplied file | Use in film |
| --- | --- |
| `stylesync_logo_colors.png`, `stylesync_letterings.png` | Original coloured mark and wordmark, copied byte for byte. The film scales and moves both as a group. |
| `vton choosing clothes (2).png` | Cropped digital twin thumbnail. The original is small, so the enlarged twin is softer than the generated images. |
| `vton choosing clothes (3).png`, `vton choosing clothes (1).png` | References for garment controls and generation. |
| `vton done generate.png` | Cropped denim try-on result. The lower crop avoids the original overlaid Save Outfit button. |
| `ai inspo mirror page with nothing.png` | Reference for the upload screen. |
| `ai inspo mirror wit clotes.png` | Cropped AI Inspo Mirror output and jacket detail. |
| `generated outfits.png` | Gallery reference and two additional cropped saved looks. |
| `mycloset.png` | Cropped black jacket from the supplied closet screenshot. |
| `tops/buttonup_beige.png`, `tops/tshirt_black.png`, `pants/jeans_blue.png` | Supplied garment art. |

The screens are HTML recreations based on the screenshots and Flutter code. The phone shell, garment upload close-up, floating outfit choices, tap indicator, confirmation overlay, and card choreography are concept-film treatments. The in-app selection is represented with supplied or cropped clothing art. The film shows existing results and uses editorial names on gallery cards. It does not run a live generation. The gallery uses “Outfit Creator,” as requested. The inspected build calls that screen “My Outfits.”

