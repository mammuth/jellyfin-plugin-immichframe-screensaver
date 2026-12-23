using MediaBrowser.Common.Configuration;
using MediaBrowser.Common.Plugins;
using MediaBrowser.Controller;
using MediaBrowser.Controller.Plugins;
using MediaBrowser.Model.Plugins;
using MediaBrowser.Model.Serialization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.DependencyInjection;

namespace Jellyfin.Plugin.ImmichFrame;

public class PluginConfiguration : BasePluginConfiguration
{
    /// <summary>ImmichFrame address, optionally with ?authsecret=... as used in a browser.</summary>
    public string Url { get; set; } = string.Empty;

    public bool ShowCaption { get; set; } = true;

    /// <summary>Jellyfin users who get photos. Everyone else keeps the normal screensaver.</summary>
    public Guid[] UserIds { get; set; } = [];
}

public class Plugin : BasePlugin<PluginConfiguration>, IHasWebPages
{
    public Plugin(IApplicationPaths paths, IXmlSerializer serializer)
        : base(paths, serializer) => Instance = this;

    public static Plugin? Instance { get; private set; }

    public override string Name => "ImmichFrame Screensaver";

    public override Guid Id => Guid.Parse("6f0c3b1e-52a4-4c55-9d0e-3a1f7be2c9d4");

    public IEnumerable<PluginPageInfo> GetPages() =>
        [new PluginPageInfo { Name = Name, EmbeddedResourcePath = GetType().Namespace + ".configPage.html" }];
}

public class ServiceRegistrator : IPluginServiceRegistrator
{
    public void RegisterServices(IServiceCollection services, IServerApplicationHost applicationHost)
    {
        services.AddSingleton<FrameClient>();
        services.AddSingleton<ScreensaverFilter>();
        services.Configure<MvcOptions>(o => o.Filters.AddService<ScreensaverFilter>());
    }
}
