<p align="center">
  <img src="assets/tofuk8s.png" alt="Test Lab for HO-Kube logo" width="320" />
</p>

# Test Lab for HO-Kube

This repo provides a disposable Kubernetes lab for trying and validating HO-Kube against live
cluster behavior.

The first supported path is beginner-friendly and local:

1. Run the setup script.
2. Wait for the lab to report readiness.
3. Run HO-Kube against the generated lab context.
4. Review the live output.
5. Tear the lab down when you are done.

## What This Repo Is For

- stand up a small insecure-on-purpose Kubernetes environment
- help operators try HO-Kube against live findings instead of fixtures alone
- support repeatable local validation for current command behavior
- leave a clean teardown path so the lab does not linger after testing

## What This Repo Is Not

- a general Kubernetes platform project
- a production cluster template
- a replacement for the main HO-Kube repo

Use this repo for the lab environment. Use the main HO-Kube repo for the CLI, command behavior,
and release source of truth.

## Warning

This lab intentionally creates insecure Kubernetes conditions for testing and validation.

Do not run it against a shared or production-adjacent environment.

Do not leave the lab running when you are done.

## Current V1 Scope

V1 is focused on one supported operator path:

- local `kind` cluster
- script-first bring-up and teardown
- portable Kubernetes manifests
- readiness checks
- live validation hooks for HO-Kube
- one compact enterprise-style cluster story with:
  - an exposed app workload
  - a stronger-than-quiet service account path
  - a privileged host-touching ops workload
  - secret-dependent application configuration

Later work may add cloud-backed backends and attach modes, but they are not required for the first
local milestone.

## Supported Host Assumptions

The first supported path is intended for macOS or Linux with:

- Docker running locally
- `kind` installed
- `kubectl` installed
- a POSIX shell environment

The scripts will perform preflight checks before trying to create the lab.

## Quick Start

Check prerequisites:

```bash
./scripts/check-prereqs
```

Bring the lab up:

```bash
./scripts/lab-up
```

Check lab status:

```bash
./scripts/lab-status
```

When the lab reports ready, use the generated kubeconfig context with your local HO-Kube checkout.

Current generated viewpoint files:

- `.generated/kubeconfig/viewpoints/admin.kubeconfig`
- `.generated/kubeconfig/viewpoints/dev.kubeconfig`
- `.generated/kubeconfig/viewpoints/low-privilege.kubeconfig`

The first lab story currently includes:

- `payments` namespace with an exposed `storefront` workload
- `storefront-api` service account with secret-read, pod-exec, and deployment-patch access in its
  namespace
- `ops` namespace with a privileged `node-debugger` daemonset that mounts host paths
- `shared-services` namespace reserved for later cross-namespace expansion
- generated kubeconfigs for admin, dev, and lower-privilege testing

## Current Proof Boundary

The current generated viewpoints are:

- admin: full cluster-admin context from the lab kubeconfig
- dev: namespace-scoped `payments-dev`
- lower-privilege: narrower `payments-support`

This slice does not yet provide:

- validator assertions
- cloud-backed backend support
- a larger multi-cluster or provider-specific identity story

Tear the lab down:

```bash
./scripts/lab-down
```

## Portability Rule

This repo is allowed to be informed by maintainer notes and internal planning, but the published
operator workflow must stand on its own.

That means the public README and public scripts must be enough for a careful third party to:

- set the lab up
- confirm it is ready
- run HO-Kube against it
- tear it down safely

The public setup path must not rely on unpublished notes, private absolute paths, or maintainer-only
machine context.

## Current Repo Shape

- `manifests/`: portable Kubernetes lab objects
- `platforms/kind/`: local cluster backend config
- `proof-artifacts/`: generated validation outputs
- `scripts/`: setup, status, validate, and teardown entrypoints

## Current Status

This repo is being bootstrapped.

The lifecycle scripts and local backend shell are landing first. The risky workload manifests,
viewpoints, and validator contract are the next slices after the initial scaffold.
