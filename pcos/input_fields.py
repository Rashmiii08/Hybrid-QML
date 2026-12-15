"""Display metadata for the original PCOS workbook keys. See docs/input-field-audit.md."""

# Workbook Instructions sheet, rows 7–14. Keep the numeric codes in model inputs.
BLOOD_GROUPS = {11: "A+", 12: "A−", 13: "B+", 14: "B−", 15: "O+", 16: "O−", 17: "AB+", 18: "AB−"}

# Each entry gives the display label, unit (empty for categories), and optional
# measurement context. The validation policy and training bounds are separate.
_FIELDS = {
    "Age (yrs)": ("Age (years)", "years", ""),
    "Weight (Kg)": ("Weight (kg)", "kg", ""),
    "Height(Cm)": ("Height (cm)", "cm", ""),
    "BMI": ("Body mass index (kg/m²)", "kg/m²", "Use weight in kg divided by height in metres squared."),
    "Cycle(R/I)": ("Menstrual cycle regularity", "", ""),
    "Cycle length(days)": (
        "Cycle length (days, workbook definition)", "days",
        "The workbook does not distinguish bleeding duration from time between periods. Leave blank if uncertain.",
    ),
    "Weight gain(Y/N)": ("Weight gain", "", ""),
    "hair growth(Y/N)": ("Excess hair growth", "", ""),
    "Skin darkening (Y/N)": ("Skin darkening", "", ""),
    "Hair loss(Y/N)": ("Hair loss", "", ""),
    "Pimples(Y/N)": ("Acne", "", ""),
    "Fast food (Y/N)": ("Fast food consumption", "", ""),
    "Reg.Exercise(Y/N)": ("Regular exercise", "", ""),
    "Blood Group": ("Blood group", "", "Use the workbook’s ABO and Rh code. Choose Unknown if unsure."),
    "Pulse rate(bpm)": ("Pulse rate (bpm)", "bpm", "The comparison assumes a calm adult at rest."),
    "RR (breaths/min)": ("Respiratory rate (breaths/min)", "breaths/min", "The comparison assumes an adult at rest."),
    "Hb(g/dl)": ("Hemoglobin (g/dL)", "g/dL", "Use the reporting laboratory’s units and reference interval."),
    "Hip(inch)": ("Hip circumference (inches)", "inches", "Use inches for both circumferences."),
    "Waist(inch)": ("Waist circumference (inches)", "inches", "Use inches for both circumferences."),
    "Waist:Hip Ratio": ("Waist-to-hip ratio", "unitless", "Divide waist by hip circumference. Enter a decimal ratio."),
    "FSH(mIU/mL)": (
        "Follicle-stimulating hormone (FSH, mIU/mL)", "mIU/mL", "Interpretation depends on cycle phase and assay.",
    ),
    "LH(mIU/mL)": ("Luteinizing hormone (LH, mIU/mL)", "mIU/mL", "Interpretation depends on cycle phase and assay."),
    "FSH/LH": ("FSH/LH ratio", "unitless", "Divide FSH by LH from the same sample in matching units."),
    "TSH (mIU/L)": (
        "Thyroid-stimulating hormone (TSH, mIU/L)", "mIU/L", "The assay and pregnancy status can affect interpretation.",
    ),
    "AMH(ng/mL)": (
        "Anti-Müllerian hormone (ng/mL)", "ng/mL", "Age and assay matter. AMH alone cannot establish a diagnosis.",
    ),
    "PRL(ng/mL)": (
        "Prolactin (PRL, ng/mL)", "ng/mL", "Collection conditions and medication can affect interpretation.",
    ),
    "Vit D3 (ng/mL)": ("Vitamin D3 (ng/mL)", "ng/mL", "The workbook omits the vitamin D metabolite and assay."),
    "PRG(ng/mL)": ("PRG (ng/mL)", "ng/mL", "Confirm the analyte and assay. The workbook does not expand PRG."),
    "RBS(mg/dl)": ("Random blood glucose (mg/dL)", "mg/dL", "Random sample. Fasting thresholds do not apply."),
    "BP _Systolic (mmHg)": ("Systolic blood pressure (mmHg)", "mmHg", "Upper reading from the same measurement."),
    "BP _Diastolic (mmHg)": ("Diastolic blood pressure (mmHg)", "mmHg", "Lower reading from the same measurement."),
    "Follicle No. (L)": ("Left ovary follicle count", "count", "Use the whole count for the left ovary only."),
    "Follicle No. (R)": ("Right ovary follicle count", "count", "Use the whole count for the right ovary only."),
    "Avg. F size (L) (mm)": ("Average left follicle size (mm)", "mm", "Use the left ovary scan measurement."),
    "Avg. F size (R) (mm)": ("Average right follicle size (mm)", "mm", "Use the right ovary scan measurement."),
    "Endometrium (mm)": ("Endometrial thickness (mm)", "mm", "Cycle phase and scan technique matter."),
}

LABELS = {name: label for name, (label, _, _) in _FIELDS.items()}
UNITS = {name: unit for name, (_, unit, _) in _FIELDS.items()}
GUIDANCE = {name: guidance for name, (_, _, guidance) in _FIELDS.items()}
