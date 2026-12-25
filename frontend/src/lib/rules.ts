import type { RuleMeta } from "./types";

export const DEFAULT_RULES: RuleMeta[] = [
  {
    id: "R1",
    title: "Design Traffic Consistency Across Chapters",
    severity: "Critical",
    code_reference: "IRC:37-2018 Cl. 4.4 / MoRTH DPR Guidelines",
  },
  {
    id: "R2",
    title: "Project Length vs Chainage Schedule Sum",
    severity: "Critical",
    code_reference: "IRC:SP:84 / NHAI Schedule-A",
  },
  {
    id: "R3",
    title: "Culvert Count Consistency (Structures vs BOQ)",
    severity: "Major",
    code_reference: "IRC:SP:13 / MoRTH BOQ Reconciliation",
  },
  {
    id: "R4",
    title: "BOQ Line Arithmetic Verification (Qty x Rate)",
    severity: "Critical",
    code_reference: "NHAI Works Manual",
  },
  {
    id: "R5",
    title: "BOQ Total Reconciliation Against Line Sum",
    severity: "Critical",
    code_reference: "NHAI Cost Estimate Integrity",
  },
  {
    id: "R6",
    title: "Cross-Reference Completeness (Summary vs Ch. 7)",
    severity: "Major",
    code_reference: "NHAI Model DPR Checklist",
  },
  {
    id: "R7",
    title: "Required DPR Chapters Completeness",
    severity: "Major",
    code_reference: "NHAI Standard DPR Structure",
  },
  {
    id: "R8",
    title: "IRC Geometric & Subgrade Threshold Check",
    severity: "Minor",
    code_reference: "IRC:SP:84 Cl. 2.2, 2.5 / IRC:37-2018",
  },
  {
    id: "R9",
    title: "Duplicate BOQ Line Item Detection",
    severity: "Major",
    code_reference: "NHAI Works Manual / BOQ De-duplication",
  },
  {
    id: "R10",
    title: "Chainage Schedule Gap & Overlap Check",
    severity: "Major",
    code_reference: "IRC:SP:84 / NHAI Schedule-A Continuity",
  },
];
