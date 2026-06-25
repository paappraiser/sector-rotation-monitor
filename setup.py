#!/usr/bin/env python3
"""
setup.py — Sector Rotation package installer
"""

from setuptools import setup, find_packages

setup(
    name='sector_rotation',
    version='1.0.0',
    description='Sector Rotation Early Warning & Flow Tracking',
    long_description=open('README.md').read(),
    long_description_content_type='text/markdown',
    author='AQRS',
    license='MIT',
    packages=find_packages(),
    python_requires='>=3.9',
    install_requires=[
        'yfinance>=0.2.31',
        'pandas>=1.5',
        'numpy>=1.24',
        'requests>=2.28',
    ],
    entry_points={
        'console_scripts': [
            'sector-rotation-daily=sector_rotation.run_daily:main',
        ],
    },
    classifiers=[
        'Development Status :: 4 - Beta',
        'Intended Audience :: Financial and Insurance Industry',
        'Programming Language :: Python :: 3',
        'Programming Language :: Python :: 3.9',
        'Programming Language :: Python :: 3.10',
        'Programming Language :: Python :: 3.11',
        'Programming Language :: Python :: 3.12',
        'Topic :: Office/Business :: Financial :: Investment',
    ],
)
