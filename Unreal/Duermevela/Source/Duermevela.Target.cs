using UnrealBuildTool;

public class DuermevelaTarget : TargetRules
{
	public DuermevelaTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Game;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.Add("Duermevela");
	}
}
