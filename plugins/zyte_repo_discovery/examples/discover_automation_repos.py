"""Example: Using Zyte Repository Discovery Plugin."""

import asyncio
from plugins.zyte_repo_discovery.services.discovery import RepositoryDiscoveryService


async def main():
    """Example usage of repository discovery."""
    
    # In a real AAS environment, this would use hub.config
    class MockConfig(dict):
        def get(self, key, default=None):
            return super().get(key, default)
    
    config = MockConfig({
        "zyte_repo_discovery.zyte": {
            "api_key": "${ZYTE_API_KEY}",  # From .env
            "timeout": 30,
            "retries": 3
        },
        "zyte_repo_discovery.analysis": {
            "fit_score_weights": {
                "code_quality": 0.25,
                "maturity": 0.20,
                "synergy": 0.30,
                "repurpose_cost": 0.15,
                "dependencies": 0.10,
            }
        },
        "zyte_repo_discovery.caching": {
            "db_path": "artifacts/zyte_discovery.db"
        }
    })
    
    service = RepositoryDiscoveryService(config)
    
    # Example 1: Discover automation repos
    print("=== Example 1: Discovering Automation Repos ===\n")
    
    repos = await service.discover(
        language="python",
        topics=["automation", "orchestration"],
        min_stars=50,
        limit=20
    )
    
    print(f"Found {len(repos)} repositories\n")
    
    # Example 2: Analyze discovered repos
    print("=== Example 2: Analyzing Repos ===\n")
    
    if repos:
        analysis_results = await service.analyze_repos(repos)
        
        for result in analysis_results[:5]:  # Show top 5
            print(f"Repo: {result.full_name}")
            print(f"  Category: {result.category.value}")
            print(f"  Fit Score: {result.fit_score:.2f}")
            print(f"  Quality: {result.code_quality_score:.2f}")
            print(f"  Maturity: {result.maturity_score:.2f}")
            print(f"  Use Case: {result.suggested_use_case}")
            print(f"  Recommendation: {result.integration_recommendation}\n")
        
        # Example 3: Export high-potential candidates
        print("=== Example 3: Exporting High-Potential Candidates ===\n")
        
        high_potential = [r for r in analysis_results if r.fit_score >= 0.75]
        print(f"Found {len(high_potential)} high-potential candidates\n")
        
        success = await service.export_analysis(
            high_potential,
            format_type="json",
            destination="artifacts/repo_candidates.json"
        )
        
        if success:
            print("✓ Exported to artifacts/repo_candidates.json\n")
    
    # Example 4: Health check
    print("=== Example 4: Zyte Health Check ===\n")
    
    is_healthy = await service.health_check_zyte()
    status = "✓ Zyte connected" if is_healthy else "✗ Zyte connection failed"
    print(f"{status}\n")


if __name__ == "__main__":
    asyncio.run(main())
