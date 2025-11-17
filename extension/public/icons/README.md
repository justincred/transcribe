# Extension Icons

This directory should contain icon files for the Chrome extension.

## Required Icons

Create the following PNG files:

- `icon16.png` - 16x16 pixels (toolbar icon)
- `icon48.png` - 48x48 pixels (extension management page)
- `icon128.png` - 128x128 pixels (Chrome Web Store)

## Design Guidelines

- **Theme**: Microphone or waveform icon
- **Colors**: Blue/purple gradient (matches popup UI)
- **Style**: Modern, minimal, flat design
- **Background**: Transparent PNG

## Quick Icon Generation

You can create icons using:

1. **Figma/Adobe XD**: Design professionally
2. **Online Tools**:
   - https://www.canva.com/
   - https://www.figma.com/
3. **AI Generation**:
   - DALL-E, Midjourney with prompt: "minimalist microphone icon, blue gradient, flat design"

## Placeholder Creation

For development, create simple colored squares:

```bash
# Using ImageMagick
convert -size 16x16 xc:#667eea icon16.png
convert -size 48x48 xc:#667eea icon48.png
convert -size 128x128 xc:#667eea icon128.png

# Or use Python
python -c "from PIL import Image; Image.new('RGB', (16,16), '#667eea').save('icon16.png')"
python -c "from PIL import Image; Image.new('RGB', (48,48), '#667eea').save('icon48.png')"
python -c "from PIL import Image; Image.new('RGB', (128,128), '#667eea').save('icon128.png')"
```

Replace these placeholders with proper icons before production release.
