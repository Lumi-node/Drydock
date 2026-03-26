# Analyzers API Reference

Auto-generated from source code docstrings.

## Context Compiler

::: analyzers.context_compiler
    options:
      members:
        - compile_context
        - format_markdown

## Code Map

::: analyzers.codemap
    options:
      members:
        - generate_codemap
        - scan_file
        - find_entry_points
        - classify_role

## Boundary Detector

::: analyzers.boundary_detector
    options:
      members:
        - detect_boundaries
        - build_import_graph
        - detect_clusters
        - find_bridge_files
        - find_orphans

## Interface Extractor

::: analyzers.interface_extractor
    options:
      members:
        - extract_interfaces
        - extract_python_interface
        - extract_js_ts_interface
        - extract_rust_interface
        - extract_go_interface

## Dependency Analyzer

::: analyzers.dependency_analyzer
    options:
      members:
        - analyze_dependencies
        - analyze_python_deps
        - analyze_node_deps
        - analyze_rust_deps
        - analyze_go_deps

## Structure Analyzer

::: analyzers.structure_analyzer
    options:
      members:
        - analyze_structure

## Platform Detector

::: analyzers.platform_detector
    options:
      members:
        - detect_all_platforms
        - detect_platform
