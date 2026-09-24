// Single source of truth for the plugin version.
// - Plugin.cs            [BepInPlugin(Plugin.Id, Name, PluginInfo.Version)]
// - scripts/install.ps1  stamps runtime/info.json "Version" from this constant and refuses
//                        to install when the installed version is not older than it.
// To bump: change Version here, add the CHANGELOG.md entry, rebuild. Nothing else.
// The GUID (Plugin.Id = "RangerPrototype") is deliberately NOT here: it names the plugin
// folder and BepInEx config keys, so changing it is a migration, not a bump (ISSUES.md PROC-01).
namespace RangerPrototype
{
    internal static class PluginInfo
    {
        public const string Name = "Ranger Prototype";
        public const string Version = "0.8.45";
    }
}
