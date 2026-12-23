using System.Collections.Concurrent;
using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Security.Cryptography;
using Microsoft.AspNetCore.WebUtilities;

namespace Jellyfin.Plugin.ImmichFrame;

public record Photo(Guid ItemId, string Caption);

/// <summary>Talks to ImmichFrame. The auth secret stays on the server; TVs only see Jellyfin URLs.</summary>
public class FrameClient(IHttpClientFactory httpClientFactory)
{
    private static readonly TimeSpan Timeout = TimeSpan.FromSeconds(10);

    // Jellyfin's image endpoint needs no login, so photo ids must be unguessable: HMAC of the asset id, with a
    // key that lives as long as the process. Only ids handed out to an allowed user are ever resolvable.
    private readonly byte[] _key = RandomNumberGenerator.GetBytes(32);
    private readonly ConcurrentDictionary<Guid, Guid> _assetByItem = new();

    public bool TryGetAsset(Guid itemId, out Guid assetId) => _assetByItem.TryGetValue(itemId, out assetId);

    public async Task<List<Photo>> GetPhotosAsync(int limit, CancellationToken cancellationToken)
    {
        using var response = await SendAsync("api/Asset", cancellationToken).ConfigureAwait(false);
        var assets = await response.Content.ReadFromJsonAsync<List<Asset>>(cancellationToken).ConfigureAwait(false) ?? [];

        return assets
            .Where(a => string.Equals(a.Type, "IMAGE", StringComparison.OrdinalIgnoreCase))
            .Take(limit)
            .Select(a => new Photo(Register(a.Id), Caption(a)))
            .ToList();
    }

    public async Task<byte[]> GetImageAsync(Guid assetId, CancellationToken cancellationToken)
    {
        using var response = await SendAsync($"api/Asset/{assetId}/Asset?assetType=IMAGE", cancellationToken).ConfigureAwait(false);
        return await response.Content.ReadAsByteArrayAsync(cancellationToken).ConfigureAwait(false);
    }

    private static string Caption(Asset asset) => string.Join(
        " · ",
        new[] { asset.LocalDateTime?.ToString("dd.MM.yyyy", System.Globalization.CultureInfo.InvariantCulture), asset.ExifInfo?.City }
            .Where(s => !string.IsNullOrWhiteSpace(s)));

    private Guid Register(Guid assetId)
    {
        var itemId = new Guid(HMACSHA256.HashData(_key, assetId.ToByteArray()).AsSpan(0, 16));
        _assetByItem[itemId] = assetId;
        return itemId;
    }

    private async Task<HttpResponseMessage> SendAsync(string path, CancellationToken cancellationToken)
    {
        var configured = new Uri(Plugin.Instance!.Configuration.Url.Trim());
        var baseUrl = configured.GetLeftPart(UriPartial.Path).TrimEnd('/');
        using var request = new HttpRequestMessage(HttpMethod.Get, $"{baseUrl}/{path}");
        if (QueryHelpers.ParseQuery(configured.Query).TryGetValue("authsecret", out var secret))
        {
            request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", secret.ToString());
        }

        using var timeout = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
        timeout.CancelAfter(Timeout);
        var response = await httpClientFactory.CreateClient().SendAsync(request, timeout.Token).ConfigureAwait(false);
        try
        {
            return response.EnsureSuccessStatusCode();
        }
        catch
        {
            response.Dispose();
            throw;
        }
    }

    private record Asset(Guid Id, string Type, DateTimeOffset? LocalDateTime, Exif? ExifInfo);

    private record Exif(string? City);
}
