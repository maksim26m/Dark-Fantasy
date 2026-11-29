using UnrealBuildTool;

public class Duermevela : ModuleRules
{
	public Duermevela(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] {
			"Core", "CoreUObject", "Engine", "InputCore", "EnhancedInput",
			"GameplayAbilities", "GameplayTags", "GameplayTasks",
			"UMG", "Slate", "SlateCore", "CommonUI", "Niagara",
			"AIModule", "NavigationSystem", "StateTreeModule", "GameplayStateTreeModule",
			"Json", "JsonUtilities"
		});
	}
}
