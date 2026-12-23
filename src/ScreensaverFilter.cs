using System.Security.Claims;
using Jellyfin.Data.Enums;
using MediaBrowser.Model.Dto;
using MediaBrowser.Model.Entities;
using MediaBrowser.Model.Querying;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.Controllers;
using Microsoft.AspNetCore.Mvc.Filters;
using Microsoft.Extensions.Logging;

namespace Jellyfin.Plugin.ImmichFrame;

/// <summary>
/// The Android TV app has no plugin hooks, but its screensaver asks the server for random movie/series backdrops.
/// This filter answers exactly that query with ImmichFrame photos posing as movies, and serves their images.
/// Runs after Jellyfin's own authentication. Any failure falls through to the normal screensaver.
/// </summary>
public class ScreensaverFilter(FrameClient frame, ILogger<ScreensaverFilter> logger) : IAsyncActionFilter
{
    public async Task OnActionExecutionAsync(ActionExecutingContext context, ActionExecutionDelegate next)
    {
        context.Result = (context.ActionDescriptor as ControllerActionDescriptor)?.ControllerName switch
        {
            "Items" when IsScreensaverQuery(context) => await GetItemsAsync(context).ConfigureAwait(false),
            "Image" => await GetImageAsync(context).ConfigureAwait(false),
            _ => null
        };

        if (context.Result is null)
        {
            await next().ConfigureAwait(false);
        }
    }

    // Mirrors getRandomLibraryShowcaseItems() in jellyfin-androidtv's DreamViewModel.kt. The app's other random
    // queries (shuffle, random item) have a parentId or no imageTypes.
    private static bool IsScreensaverQuery(ActionExecutingContext context)
    {
        return Plugin.Instance is { Configuration: { Url.Length: > 0 } config }
            && (context.HttpContext.User.FindFirstValue("Jellyfin-Client") ?? string.Empty)
                .StartsWith("Jellyfin for Android TV", StringComparison.Ordinal)
            && Guid.TryParse(context.HttpContext.User.FindFirstValue("Jellyfin-UserId"), out var userId)
            && config.UserIds.Contains(userId)
            && Arg(context, "parentId") is null
            && Arg(context, "sortBy") is ItemSortBy[] and [ItemSortBy.Random]
            && Arg(context, "imageTypes") is ImageType[] and [ImageType.Backdrop]
            && Arg(context, "includeItemTypes") is BaseItemKind[] { Length: 2 } types
            && types.Contains(BaseItemKind.Movie)
            && types.Contains(BaseItemKind.Series);
    }

    private static object? Arg(ActionExecutingContext context, string name) =>
        context.ActionArguments.TryGetValue(name, out var value) ? value : null;

    private async Task<IActionResult?> GetItemsAsync(ActionExecutingContext context)
    {
        try
        {
            var limit = Arg(context, "limit") as int? ?? 60;
            var photos = await frame.GetPhotosAsync(limit, context.HttpContext.RequestAborted).ConfigureAwait(false);
            if (photos.Count == 0)
            {
                logger.LogWarning("ImmichFrame returned no photos, using the normal screensaver");
                return null;
            }

            var showCaption = Plugin.Instance!.Configuration.ShowCaption;
            var items = photos.Select(p => new BaseItemDto
            {
                Id = p.ItemId,
                Type = BaseItemKind.Movie,
                Name = showCaption ? p.Caption : string.Empty,
                ImageTags = [],
                BackdropImageTags = [p.ItemId.ToString("N")]
            }).ToList();
            return new OkObjectResult(new QueryResult<BaseItemDto>(items));
        }
        catch (Exception ex) when (!context.HttpContext.RequestAborted.IsCancellationRequested)
        {
            logger.LogWarning(ex, "ImmichFrame not usable, using the normal screensaver");
            return null;
        }
    }

    private async Task<IActionResult?> GetImageAsync(ActionExecutingContext context)
    {
        if (Arg(context, "itemId") is not Guid itemId || !frame.TryGetAsset(itemId, out var assetId))
        {
            return null;
        }

        try
        {
            var image = await frame.GetImageAsync(assetId, context.HttpContext.RequestAborted).ConfigureAwait(false);
            return new FileContentResult(PhotoRenderer.FitForTv(image), "image/jpeg");
        }
        catch (Exception ex) when (!context.HttpContext.RequestAborted.IsCancellationRequested)
        {
            logger.LogWarning(ex, "Could not load a photo from ImmichFrame");
            return new NotFoundResult();
        }
    }
}
