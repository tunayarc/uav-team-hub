# Kossiakoff Ch 20–22: System of Systems Engineering; Enterprise Systems Engineering; Systems Security Engineering
*Source: Kossiakoff et al., 3rd ed., Ch 20, 21, 22*

## Core Idea
Three extensions of traditional SE (TSE):
- **SoS engineering**: combine independent systems to achieve what no single system can.
- **Enterprise SE**: engineer the people, processes and technology of an organization toward its objectives.
- **Systems security engineering (SSE)**: build security into the system holistically so it can execute its mission despite threats.

## Frameworks Introduced
- **SoS vs. TSE differences**:

  | Aspect | TSE (single system) | SoS |
  |---|---|---|
  | Scope | Well defined | Variable; constituents added, modified or removed |
  | Requirements | Formal, life-cycle driven | Less formal; constituents manage their own |
  | Architecture | Controlled by the developer | Weakly controlled; centred on interfaces |
  | Testing | One sponsor, dedicated ranges | Unclear ownership of resources and data |
  | Acquisition | Established process | Often none (except directed SoS) |

- **Four SoS types**:
  - **Directed**: central management and purpose.
  - **Acknowledged**: recognized objectives and a manager, but the constituents keep their independence.
  - **Collaborative**: voluntary cooperation.
  - **Virtual**: no central management or agreed purpose.
- **Maier's (1998) SoS attributes**:
  1. operational independence
  2. managerial independence
  3. geographic distribution
  4. emergent behaviour
  5. evolutionary development
- **SoS challenges**: who is in charge? interfaces and upgrades; interoperability.
- **Enterprise SE (ESE) processes**:
  - technology development
  - capabilities-based engineering analysis
  - enterprise architecture
  - strategic technical planning
  - enterprise assessment and analysis
- **SSE questions / types of security**:
  - critical functional analysis
  - critical interface analysis
  - access to the system
  - physical security
  - data security
  - operational security
  - a security framework
  - The SSE engineer takes a holistic view of the threats.

## Key Concepts
- **SoS / SoSE**: system of systems / its engineering.
- **Constituent system**: an independent system that participates in an SoS.
- **Emergent behaviour**: SoS-level behaviour not present in any constituent.
- **Enterprise**: an organization (people + processes + technology) pursuing objectives in its environment.
- **Capabilities-based analysis**: planning by the capabilities needed rather than the systems owned.
- **SSE**: systems security engineering.
- **Critical function / critical interface analysis**: identifying what must be protected and through which paths it can be attacked.

## Mental Models
- **In an SoS, you engineer interfaces and incentives, not internals**: you rarely control the constituents.
- **Security is a system property**: it cannot be bolted on, because it follows the critical functions and interfaces.
- **Ask "who's in charge?" first in any SoS**: the answer decides the governance, the testing and the upgrades.

## Anti-patterns
- **Treating an SoS like a single system**: assuming control over constituents you don't own.
- **Security as an afterthought**: unprotected links and default credentials.
- **Enterprise "architecture" without strategy**: diagrams with no link to capabilities or decisions.

## Worked Example
*Applied illustration:*
- **SoS**: a competition environment where the UAV, the GCS, the RC link, the organizer's scoring and safety systems, and other teams' aircraft operate together. It is an *acknowledged* SoS: the organizer sets the rules and frequencies, each team runs its own system. The interface rules (frequencies, geofence, telemetry format) are the SoS architecture.
- **SSE** on the UAV:
  - Critical functions: failsafe, geofence, release.
  - Critical interfaces: telemetry and RC links. Mitigations: a link encryption/ID where available, a refusal to accept unauthenticated mission uploads, and a physical arming switch.
  - Data security: logs and parameters protected from accidental overwrite.

## Key Takeaways
1. Identify whether you are in an SoS and of which type (directed, acknowledged, collaborative, virtual).
2. In an SoS, focus on interfaces, interoperability and governance ("who's in charge?").
3. ESE applies SE to organizations via enterprise architecture and capability analysis.
4. Build security in through critical function and interface analysis, access, physical, data and operational security.
5. Expect emergent behaviour and evolutionary change in SoS and enterprises.

## Connects To
- **Kossiakoff Ch 2**: SoS characteristics within complexity.
- **Kossiakoff Ch 17**: SoS testing.
- **NASA Ch 6.3**: interface management as the SoS backbone.
