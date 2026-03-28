# OpenCode Integration Implementation Checklist

## Status Summary (as of March 28, 2026)

**Overall Completion: PHASES 1-2 COMPLETE**

- Phase 1: ✅ COMPLETE (3/3 plugins integrated: zyte_repo_discovery, home_assistant, autoscrap_mimic)
- Phase 2: ✅ COMPLETE (6/6 plugins integrated: game_automation, local_agent_host, airflow_orchestration, maelstrom, penpot, ngrok_plugin)
- Phase 3: ✅ ANALYSIS COMPLETE - No further integrations needed (current codebase superior to all sandbox versions)
- **Total Integrated: 9 plugins, 542KB functionality, 100+ files**
- **Git Commits: 17 ahead of origin/main**

See PHASE3_OPENCODE_INTEGRATION_ANALYSIS.md for comprehensive findings.

---

## Phase 1: Critical Path (5-8 hours) - ✅ COMPLETE

### 1. zyte_repo_discovery
- [ ] Copy all 22 files from eager-knight
- [ ] Review IMPLEMENTATION_SUMMARY.md
- [ ] Review INTEGRATION_GUIDE.md
- [ ] Install dependencies: pip install -r requirements.txt
- [ ] Test GitHub scraper functionality
- [ ] Test Zyte API integration
- [ ] Test caching system
- [ ] Validate plugin registration
- [ ] Run example: discover_automation_repos.py
- [ ] Estimated time: 2-3 hours

### 2. home_assistant
- [ ] Copy all 7 files from eager-knight
- [ ] Review enhanced_home_assistant.py
- [ ] Install dependencies: homeassistant-api, websockets, aiohttp
- [ ] Configure aas-plugin.json with HA instance details
- [ ] Test device discovery
- [ ] Test entity state reading
- [ ] Test service calls (turn on/off)
- [ ] Test event listening
- [ ] Validate Home Assistant connection
- [ ] Run integration tests
- [ ] Estimated time: 1-2 hours

### 3. autoscrap_mimic
- [ ] Copy all 8 files from eager-knight
- [ ] Verify Merlin is available (optional but recommended)
- [ ] Install dependencies: beautifulsoup4, requests, aiohttp
- [ ] Review README.md for features and usage
- [ ] Configure aas-plugin.json for Merlin models
- [ ] Test single URL scraping
- [ ] Test batch processing
- [ ] Test pattern learning
- [ ] Test error handling
- [ ] Validate Merlin integration (if Merlin available)
- [ ] Estimated time: 2-3 hours

## Phase 2: High Value (4-6 hours)

### 4. game_automation
- [ ] Review 5 new files in eager-knight version
- [ ] Compare with current implementation
- [ ] Copy new files
- [ ] Test game state detection
- [ ] Test input handling
- [ ] Test new adapters
- [ ] Run compatibility tests
- [ ] Estimated time: 2-4 hours

### 5. local_agent_host (REVERSE MERGE)
- [ ] Review step_back.py in curious-moon
- [ ] Review continue_loop.py in curious-moon
- [ ] Merge features into eager-knight structure
- [ ] Test step-back reasoning
- [ ] Test continue loop logic
- [ ] Verify no conflicts with existing logic
- [ ] Estimated time: 1-2 hours

### 6. maelstrom
- [ ] Review 3 new files in eager-knight
- [ ] Copy new service adapter improvements
- [ ] Test service adapters
- [ ] Verify backward compatibility
- [ ] Estimated time: 1-2 hours

## Phase 3: Additional (2-3 hours)

### Small Plugin Improvements (batch integration)
- [ ] home_assistant_integration (1 new file)
- [ ] airflow_orchestration (1 new file)
- [ ] penpot (4 new files)
- [ ] ngrok_plugin (2 new files)
- [ ] dev_studio (2 new files)
- [ ] aas_installer_ui_refresh (1 new file)
- [ ] devtoys (1 new file)
- [ ] plugin_dependency_probe (1 new file)
- [ ] plugin_intent_router (1 new file)
- [ ] plugin_runtime_bridge (1 new file)
- [ ] plugin_capability_mapper (1 new file)
- [ ] universalization (2 new files)
- [ ] sysadmin (1 new file)
- [ ] Test all together
- [ ] Estimated time: 2-3 hours

## Phase 4: Validation & Testing (2-4 hours)

### Comprehensive Testing
- [ ] All plugins functional
- [ ] No dependency conflicts
- [ ] No breaking changes
- [ ] Performance acceptable
- [ ] Error handling works
- [ ] All tests passing

### Documentation
- [ ] Update README.md with new features
- [ ] Document new plugin capabilities
- [ ] Create integration examples
- [ ] Update troubleshooting guide
- [ ] Estimated time: 1-2 hours

### Performance & Optimization
- [ ] Run performance baseline
- [ ] Identify bottlenecks
- [ ] Optimize if needed
- [ ] Document performance metrics
- [ ] Estimated time: 1-2 hours

## Investigation Items (Before/After)

### Unique Plugins
- [ ] Investigate capability_miner (lite-tier only)
  - [ ] Determine if superseded or valuable
  - [ ] Decide: keep, remove, or integrate
  
- [ ] Investigate federation_capability_adapter (lite-tier only)
  - [ ] Determine if legacy or current
  - [ ] Decide: keep, remove, or integrate

## Quality Assurance

### Code Review
- [ ] All copied files reviewed
- [ ] No conflicts detected
- [ ] Dependencies verified
- [ ] Documentation complete
- [ ] Examples working

### Testing
- [ ] Unit tests pass
- [ ] Integration tests pass
- [ ] Manual testing complete
- [ ] Edge cases tested
- [ ] Error scenarios tested

### Deployment
- [ ] Staging environment tested
- [ ] Rollback plan ready
- [ ] No data loss risk
- [ ] Performance acceptable
- [ ] Ready for production

## Timeline

| Phase | Duration | Status |
|-------|----------|--------|
| Phase 1 | 5-8 hours | CRITICAL - Do First |
| Phase 2 | 4-6 hours | HIGH - Do Second |
| Phase 3 | 2-3 hours | MEDIUM - Do Third |
| Phase 4 | 2-4 hours | LOW - Do Last |
| **TOTAL** | **13-25 hours** | **RECOMMENDED** |

## Success Criteria

- [ ] All plugins from Phase 1 functional
- [ ] All improvements from Phase 2 integrated
- [ ] All plugins from Phase 3 working
- [ ] Comprehensive testing complete
- [ ] No performance degradation
- [ ] Documentation updated
- [ ] Ready for production deployment

## Notes

- Phases can overlap for better time management
- Phase 1 has zero risk and should be done immediately
- Phase 2 has medium risk and should be reviewed before integration
- Phase 3 and 4 are polish and validation
- Estimated total time: 13-25 hours (1-3 weeks with other work)

## Resources

- OPENCODE_ANALYSIS.md - Comprehensive analysis
- PLUGIN_COMPARISON.csv - Quick reference
- CRITICAL_INTEGRATION_GUIDE.md - Step-by-step guides
- OPENCODE_FINAL_SUMMARY.txt - Executive summary
