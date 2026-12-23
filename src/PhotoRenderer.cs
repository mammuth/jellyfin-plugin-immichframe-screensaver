using SkiaSharp;

namespace Jellyfin.Plugin.ImmichFrame;

/// <summary>
/// Renders a photo to 1920x1080. The app crops to fill the screen, which would cut heads off portrait photos,
/// so those are shown whole on a blurred copy of themselves. Landscape photos fill the screen.
/// </summary>
public static class PhotoRenderer
{
    private const int Width = 1920;
    private const int Height = 1080;
    private static readonly SKSamplingOptions Sampling = new(SKFilterMode.Linear, SKMipmapMode.Linear);

    public static byte[] FitForTv(byte[] data)
    {
        using var photo = SKImage.FromEncodedData(data) ?? throw new InvalidDataException("Not a readable image");
        using var surface = SKSurface.Create(new SKImageInfo(Width, Height, SKColorType.Rgba8888, SKAlphaType.Opaque));
        var canvas = surface.Canvas;
        var fill = Math.Max((float)Width / photo.Width, (float)Height / photo.Height);

        if ((float)photo.Width / photo.Height >= 1.2f)
        {
            canvas.DrawImage(photo, Centered(photo, fill), Sampling);
        }
        else
        {
            using var blur = SKImageFilter.CreateBlur(40, 40);
            using var dim = SKColorFilter.CreateBlendMode(new SKColor(0, 0, 0, 110), SKBlendMode.SrcOver);
            using var paint = new SKPaint { ImageFilter = blur, ColorFilter = dim };
            canvas.DrawImage(photo, Centered(photo, fill * 1.1f), Sampling, paint);

            // The app slowly zooms to 110%; leave room so the photo is never cut.
            canvas.DrawImage(photo, Centered(photo, Height / 1.1f / photo.Height), Sampling);
        }

        using var snapshot = surface.Snapshot();
        using var jpeg = snapshot.Encode(SKEncodedImageFormat.Jpeg, 90);
        return jpeg.ToArray();
    }

    private static SKRect Centered(SKImage image, float scale)
    {
        var (w, h) = (image.Width * scale, image.Height * scale);
        return SKRect.Create((Width - w) / 2, (Height - h) / 2, w, h);
    }
}
