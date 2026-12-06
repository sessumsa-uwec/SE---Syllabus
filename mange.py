"""Compatibility entry point for the original filename."""
import runpy


if __name__ == "__main__":
    runpy.run_module("manage", run_name="__main__")
