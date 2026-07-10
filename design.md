# Goal Architect — Frontend Design Specification

This document defines the official design system tokens, typography rules, component layouts, and animation specs for the **Goal Architect** mobile viewport. 

---

## 1. The Color Palette (Midnight Cyber Punk)

This design completely avoids generic slate/grey dark modes. It utilizes a high-contrast, deeply saturated space-indigo foundation paired with laser-sharp, neon structural indicators that mimic premium mobile dashboards (e.g., Jazz World/SIMOSA micro-incentive modules).

### Core Brand Surfaces
| Token Name | Hex Value | Spatial Use Case |
| :--- | :--- | :--- |
| `BgDeepVoid` | `#070712` | Absolute canvas/scaffold background |
| `SurfaceCard` | `#111126` | Resting task card background layer |
| `SurfaceCardHover` | `#171735` | Compressed state / Active element background |
| `StrokeMuted` | `#222244` | Inactive borders, timelines, and connection rails |

### Status & Signal Accents
| Token Name | Hex Value | Interface Meaning | Glow Properties |
| :--- | :--- | :--- | :--- |
| `NeonCyan` | `#00FFCC` | **Active State:** Current milestone/task | `rgba(0, 255, 204, 0.45)`, 16px blur |
| `HyperPurple` | `#7B2CBF` | **Completed State:** Solidified path | No glow, text drops to 35% opacity |
| `VividAmber` | `#FF9F43` | **Rescheduled State:** Shifted pipeline | `rgba(255, 159, 67, 0.2)`, 8px border hue |
| `StasisGrey` | `#4A4A6A` | **Locked State:** Future hidden content | Desaturated, blurred vector assets |

---

## 2. Typography System

We use a high-performance sans-serif geometric typeface pairing (**Plus Jakarta Sans** for structure, **Space Grotesk** for mathematical data/dates) to reinforce the "engineered engine" theme.

* **Screen Header:** `Plus Jakarta Sans`, 24pt, Bold, White, Tracking: `-0.5px`
* **Card Task Title:** `Plus Jakarta Sans`, 14pt, SemiBold, White (Active) / White38 (Completed)
* **Timeline Date Stamp:** `Space Grotesk`, 10pt, Bold, Regular-Caps, Tracking: `1.5px`, Color: `NeonCyan`
* **Badge Meta Text:** `Space Grotesk`, 9pt, Black (on Amber/Cyan backdrops), Font Weight: `900`

---

## 3. Geometric Layout Constraints

To prevent text clipping or interface layout wrapping errors on narrow smartphone screens (such as compact iOS or Android builds), the components follow a strict horizontal allocation budget:

```text
+-----------------------------------------------------------------------+
|  [ 24px Margin ]                                    [ 24px Margin ]   |
|                                                                       |
|  ( Node ) ------ ( Rail Line Width: 3px ) -------> [ Task Card ]      |
|  Width: 24px                                        Max Width: 280px  |
|  Height: 24px                                      Padding: 16px      |
+-----------------------------------------------------------------------+
```

* **Milestone UI Constraints:** Title text **MUST NOT** exceed 40 characters.
* **Task Card Constraints:** Title text **MUST NOT** exceed 60 characters. If overflow happens due to multi-line wrapping, cards expand vertically via adaptive layout engines (`IntrinsicHeight` wrappers), maintaining cross-axis scaling ratios.

---

## 4. Tactile Micro-Interactions & Motion Guide

Every state mutation inside the widget architecture is driven by physics-based simulations rather than rigid linear progression clocks.

```
       [USER TAP DOWN]
              │
              ▼
   Scale down instantly to 0.94x (Damped Spring)
              │
              ▼
       [USER TAP RELEASE]
              │
       ┌──────┴──────┐
       ▼             ▼
Draw Checkmark     Fire Hardware Canvas Particle Burst
(Purple Fill)      (14 Intersecting Polar Vectors over 500ms)
```

### Motion Design Implementation Blueprints

1. **The Bounce:** Pointer tracking calls fire scale transitions utilizing a fast interpolation parameter. Transitioning from natural boundaries `1.0 -> 0.94` inside a `90ms` runtime, preventing visual sluggishness.
2. **The Reschedule Shifting Wave:** When backend logic outputs calculated calendar date adjustments, layout nodes execute a staggered cascade transformation:

$$\text{Index Processing Delay} = \text{index} \times 40\text{ms}$$

This avoids updating the grid simultaneously, generating an organic, liquid wave movement running down the screen container stack.
3. **The Stamp Vector:** Badges overlaying rescheduled entries utilize an overshoot translation formula (`Curves.easeOutBack`) to arrive at their top-right anchors, dropping into place like a real physical ink stamp.
