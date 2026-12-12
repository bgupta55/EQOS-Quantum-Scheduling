from setuptools import setup, find_packages

setup(
    name="eqos",
    version="1.0.0",
    description="Energy-Aware Quantum Orchestration and Scheduling for Hybrid Quantum-HPC Workloads",
    author="Bhanwar Gupta, Sanjeev Rana",
    author_email="bgupta55@gmail.com",
    packages=find_packages(),
    python_requires=">=3.9",
    install_requires=[
        "qiskit>=1.0.0",
        "qiskit-aer>=0.14.0",
        "numpy>=1.24.0",
        "scipy>=1.10.0",
        "pandas>=2.0.0",
        "matplotlib>=3.7.0",
        "requests>=2.28.0",
    ],
    classifiers=[
        "Programming Language :: Python :: 3",
        "License :: OSI Approved :: MIT License",
        "Topic :: Scientific/Engineering :: Physics",
        "Topic :: System :: Distributed Computing",
    ],
)
