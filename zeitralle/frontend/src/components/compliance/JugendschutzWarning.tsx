import React from "react";
import { ComplianceStatusBadge } from "./ComplianceStatusBadge";

interface JugendschutzWarningProps {
  employeeId: string;
  employeeName: string;
  altersgruppe: "KIND" | "JUGENDLICH" | "VOLLJAEHRIG";
  status: "GREEN" | "YELLOW" | "RED";
  remainingDailyHours: number;
  remainingWeeklyHours: number;
  violations?: Array<{ type: string; description: string; date: string }>;
}

export const JugendschutzWarning: React.FC<JugendschutzWarningProps> = ({
  employeeName,
  altersgruppe,
  status,
  remainingDailyHours,
  remainingWeeklyHours,
  violations = [],
}) => {
  if (altersgruppe === "VOLLJAEHRIG") return null;

  const bgColor = status === "RED" ? "bg-red-50 border-red-200" :
                  status === "YELLOW" ? "bg-yellow-50 border-yellow-200" : "bg-blue-50 border-blue-200";

  return (
    <div className={"rounded-lg p-4 mb-4 border " + bgColor}>
      <div className="flex items-start justify-between">
        <div className="flex items-center">
          <span className="text-2xl mr-3">{altersgruppe === "KIND" ? "👶" : "🧒"}</span>
          <div>
            <h3 className="font-semibold text-gray-900">JArbSchG-Schutz aktiv</h3>
            <p className="text-sm text-gray-600">
              {employeeName} ({altersgruppe === "KIND" ? "Kind" : "Jugendlicher"})
            </p>
          </div>
        </div>
        <ComplianceStatusBadge status={status} />
      </div>
      <div className="mt-4 grid grid-cols-2 gap-4">
        <div className="bg-white rounded p-3">
          <p className="text-xs text-gray-500 uppercase">Verbleibend heute</p>
          <p className={"text-xl font-bold " + (remainingDailyHours <= 1 ? "text-red-600" : "text-gray-900")}>
            {remainingDailyHours.toFixed(1)}h
          </p>
        </div>
        <div className="bg-white rounded p-3">
          <p className="text-xs text-gray-500 uppercase">Verbleibend Woche</p>
          <p className={"text-xl font-bold " + (remainingWeeklyHours <= 5 ? "text-red-600" : "text-gray-900")}>
            {remainingWeeklyHours.toFixed(1)}h
          </p>
        </div>
      </div>
      {violations.length > 0 && (
        <div className="mt-4">
          <h4 className="text-sm font-semibold text-red-800 mb-2">Aktive Verstoesse</h4>
          <ul className="space-y-1">
            {violations.map((v, idx) => (
              <li key={idx} className="text-sm text-red-700">⚠ {v.description}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
};
