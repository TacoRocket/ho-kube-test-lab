# Security Policy

## Scope

This repository contains a public Kubernetes test lab for validating HO-Kube against a disposable,
insecure-on-purpose environment.

Please do not report the following as security issues by themselves when they match the documented
lab shape:

- exposed services that are part of the intended proof story
- intentionally risky RBAC used for validation
- privileged or host-touching workloads that are documented lab objects
- secret-bearing test configuration that is intentionally present for HO-Kube detection

Those choices are intentional inside this disposable lab. The real security concern is whether the
repo leaks sensitive material, broadens risk beyond the documented boundary, or creates unsafe
defaults for operators using the lab.

## Report A Vulnerability

If you find a real security issue in this repository or its automation:

- use GitHub's private vulnerability reporting for this repository if available
- otherwise open a public issue only for non-sensitive hardening suggestions
- do not publish credentials, kubeconfigs, tokens, proof artifacts, or machine-local secrets in a
  public issue

Examples worth reporting privately:

- accidental credential or secret exposure in the repo or workflows
- unsafe GitHub Actions permissions or supply-chain exposure
- validation or setup behavior that writes sensitive local material unexpectedly
- lab defaults that exceed the documented blast radius

## Handling Guidance

When using this repo:

- run the lab only in a disposable local or cloud environment
- do not point the scripts at a shared or production-adjacent cluster
- treat generated proof artifacts as sensitive until reviewed
- tear the lab down when validation is complete
