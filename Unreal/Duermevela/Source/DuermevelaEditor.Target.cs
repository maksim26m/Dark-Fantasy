using UnrealBuildTool;

public class DuermevelaEditorTarget : TargetRules
{
	public DuermevelaEditorTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Editor;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.Add("Duermevela");
	}
}
