import { useMutation, useQuery } from "@tanstack/react-query";
import { useRef, useState, type FormEvent } from "react";

import {
  calcHomeAir,
  fetchHomeAirTips,
  fetchHousehold,
  type HomeAirCalcRequest,
} from "../../lib/api";
import { HomeAirForm, HomeAirResults, type FieldErrors } from "./HomeAirSections";

interface NumericRule {
  field: keyof FieldErrors;
  raw: string;
  min: number;
  max: number;
  message: string;
}

function validateRoomInputs(
  lengthStr: string,
  widthStr: string,
  heightStr: string,
  cadrStr: string
): { errors: FieldErrors } | { payload: HomeAirCalcRequest } {
  const rules: NumericRule[] = [
    {
      field: "length_m",
      raw: lengthStr,
      min: 0.5,
      max: 50,
      message: "Length must be between 0.5 and 50 m.",
    },
    {
      field: "width_m",
      raw: widthStr,
      min: 0.5,
      max: 50,
      message: "Width must be between 0.5 and 50 m.",
    },
    {
      field: "height_m",
      raw: heightStr,
      min: 1.5,
      max: 10,
      message: "Ceiling height must be between 1.5 and 10 m.",
    },
    {
      field: "cadr_m3h",
      raw: cadrStr,
      min: 20,
      max: 2000,
      message: "CADR must be between 20 and 2000 m³/h.",
    },
  ];
  const errors: FieldErrors = {};
  for (const rule of rules) {
    const val = Number(rule.raw);
    if (!Number.isFinite(val) || val < rule.min || val > rule.max) {
      errors[rule.field] = rule.message;
    }
  }
  if (Object.keys(errors).length > 0) return { errors };
  return {
    payload: {
      length_m: Number(lengthStr),
      width_m: Number(widthStr),
      height_m: Number(heightStr),
      cadr_m3h: Number(cadrStr),
    },
  };
}

export default function HomeAirPage() {
  const [lengthStr, setLengthStr] = useState("3.5");
  const [widthStr, setWidthStr] = useState("3.0");
  const [heightStr, setHeightStr] = useState("2.8");
  const [cadrStr, setCadrStr] = useState("250");
  const [errors, setErrors] = useState<FieldErrors>({});

  const errorSummaryRef = useRef<HTMLDivElement>(null);

  const householdQuery = useQuery({
    queryKey: ["household"],
    queryFn: fetchHousehold,
    retry: false,
  });

  const loc = householdQuery.data?.location;

  const tipsQuery = useQuery({
    queryKey: ["home-air", "tips", loc?.lat, loc?.lon],
    queryFn: () => {
      if (!loc) throw new Error("Location missing");
      return fetchHomeAirTips(loc.lat, loc.lon);
    },
    enabled: Boolean(loc),
  });

  const calcMutation = useMutation({
    mutationFn: (payload: HomeAirCalcRequest) => calcHomeAir(payload),
  });

  const validateAndSubmit = (event: FormEvent) => {
    event.preventDefault();
    const result = validateRoomInputs(lengthStr, widthStr, heightStr, cadrStr);
    if ("errors" in result) {
      setErrors(result.errors);
      window.setTimeout(() => errorSummaryRef.current?.focus(), 0);
      return;
    }
    setErrors({});
    calcMutation.mutate(result.payload);
  };

  return (
    <div className="space-y-6">
      <div className="space-y-2">
        <h1>Home Air</h1>
        <p className="max-w-[720px] text-text-2">
          Check how many air changes per hour (ACH) your purifier delivers for your room size.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <HomeAirForm
          lengthStr={lengthStr}
          widthStr={widthStr}
          heightStr={heightStr}
          cadrStr={cadrStr}
          errors={errors}
          errorSummaryRef={errorSummaryRef}
          isPending={calcMutation.isPending}
          onLengthChange={setLengthStr}
          onWidthChange={setWidthStr}
          onHeightChange={setHeightStr}
          onCadrChange={setCadrStr}
          onSubmit={validateAndSubmit}
        />
        <HomeAirResults calcResult={calcMutation.data} tips={tipsQuery.data} />
      </div>
    </div>
  );
}
