export const DISCLAIMER =
  "RxLens AI is a clinical decision-support and information tool. It does not replace a licensed " +
  "doctor or pharmacist. The absence of a warning does NOT mean a combination is safe. Always confirm " +
  "with a healthcare professional before starting, stopping or changing any medicine.";

export default function Disclaimer() {
  return (
    <footer className="disclaimer" role="note">
      <strong>Medical disclaimer: </strong>
      {DISCLAIMER}
    </footer>
  );
}
