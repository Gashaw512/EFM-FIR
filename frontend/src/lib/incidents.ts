import { api } from "./api";

export type Severity = "Low" | "Medium" | "High" | "Critical";

export interface RefItem {
  id: string;
  name: string;
  code?: string | null;
  description?: string | null;
  is_active?: boolean;
  fraud_type_id?: string | null;
  can_register?: boolean | null;
}

export interface IncidentListItem {
  id: string;
  incident_ref: string;
  registered_by_user_id: string;
  date_detected: string | null;
  channel: string | null;
  fraud_category: string | null;
  fraud_type: string | null;
  severity: Severity | null;
  brief_description: string | null;
  financial_loss: string | null;
  amount_recovered: string | null;
  net_loss: string | null;
  currency: string | null;
  status: string | null;
  registered_by: string;
  responsible_branch: string | null;
  branch_id?: string | null;
  imported_from_excel: boolean;
  import_batch_id: string | null;
  import_source_row: number | null;
  import_missing_fields: string[];
  import_outcome: string | null;
  imported_source_status: string | null;
}

export interface StatusHistoryItem {
  from_status: string | null;
  to_status: string;
  changed_by: string;
  changed_at: string;
  reason: string | null;
}

export interface IncidentEntityAssociation {
  entity_id: string;
  entity_ref: string;
  entity_type: string;
  full_name: string | null;
  full_name_restricted: boolean;
  role: string | null;
  association_status: string;
  confidence: string | null;
}

export interface IncidentIndicatorAssociation {
  indicator_id: string;
  indicator_type: string;
  value: string;
  role: string | null;
}

export interface IncidentVictimAssociation {
  victim_id: string;
  victim_ref: string;
  full_name: string | null;
  customer_reference: string | null;
  branch: string | null;
  claim_status: string | null;
  notification_status: string | null;
}

export interface IncidentVictimAssociationHistoryItem {
  victim_ref: string;
  action: "Linked" | "Unlinked";
  changed_by: string | null;
  changed_at: string;
}

export interface RelatedHistoricalIncident {
  incident_id: string;
  incident_ref: string;
  relationship: string;
}

export interface IncidentDetail extends IncidentListItem {
  view_scope: "full" | "oversight";
  historical_excel_registrar: string | null;
  fraud_category_id: string | null;
  fraud_type_id: string | null;
  fraud_scenario_id: string | null;
  fraud_scenario_code: string | null;
  fraud_scenario_name: string | null;
  primary_department_name: string | null;
  supporting_department_names: string[];
  incident_date: string | null;
  date_reported: string | null;
  detailed_description: string | null;
  control_gap_identified: string | null;
  amount_involved: string | null;
  detection_method: string | null;
  incident_location: string | null;
  external_reference: string | null;
  transaction_reference: string | null;
  investigation_status: string | null;
  is_confirmed_fraud: boolean;
  assigned_officer: string | null;
  created_at: string;
  updated_at: string;
  status_history: StatusHistoryItem[];
  associated_victims: IncidentVictimAssociation[];
  victim_association_history: IncidentVictimAssociationHistoryItem[];
  associated_entities: IncidentEntityAssociation[];
  associated_indicators: IncidentIndicatorAssociation[];
  related_historical_incidents: RelatedHistoricalIncident[];
}

export interface IncidentPage {
  items: IncidentListItem[];
  total: number;
  page: number;
  page_size: number;
}

export function moneyText(value: string): string {
  const [whole = "0", fraction = "00"] = value.split(".");
  const grouped = whole.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return `${grouped}.${fraction.padEnd(2, "0").slice(0, 2)}`;
}

const dateFormatter = new Intl.DateTimeFormat("en-GB", { day: "2-digit", month: "short", year: "numeric", timeZone: "UTC" });

export function dateText(value: string | null | undefined): string {
  if (!value) return "Not recorded";
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(value);
  if (!match) return value;
  const date = new Date(Date.UTC(Number(match[1]), Number(match[2]) - 1, Number(match[3])));
  return Number.isNaN(date.getTime()) ? value : dateFormatter.format(date);
}

export function monthText(value: string): string {
  const match = /^(\d{4})-(\d{2})$/.exec(value);
  if (!match) return value;
  return new Intl.DateTimeFormat("en-GB", { month: "short", year: "numeric", timeZone: "UTC" })
    .format(new Date(Date.UTC(Number(match[1]), Number(match[2]) - 1, 1)));
}

export function netLossText(loss: string, recovered: string): string {
  try {
    const cents = (text: string) => {
      const [whole = "0", fraction = ""] = text.split(".");
      return BigInt(whole || "0") * 100n + BigInt((fraction + "00").slice(0, 2));
    };
    const value = cents(loss) - cents(recovered);
    const sign = value < 0n ? "-" : "";
    const absolute = value < 0n ? -value : value;
    return `${sign}${absolute / 100n}.${String(absolute % 100n).padStart(2, "0")}`;
  } catch {
    return "—";
  }
}

export const incidentApi = {
  list: async (params: Record<string, string | number>) => (await api.get<IncidentPage>("/incidents", { params })).data,
  detail: async (id: string) => (await api.get<IncidentDetail>(`/incidents/${id}`)).data,
  categories: async () => (await api.get<RefItem[]>("/reference/fraud-types")).data,
  types: async (categoryId: string) =>
    (await api.get<RefItem[]>("/reference/fraud-subtypes", { params: { fraud_type_id: categoryId } })).data,
  statuses: async () => (await api.get<RefItem[]>("/reference/statuses")).data,
  channels: async () => (await api.get<string[]>("/reference/channels")).data,
};
