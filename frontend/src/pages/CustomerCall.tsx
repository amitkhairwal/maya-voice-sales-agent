import { PhoneCall, PhoneOff } from "lucide-react";
import { Transcript } from "../components/Transcript";
import { useCall } from "../hooks/useCall";
import { VoiceBars } from "./LiveCall";

/** Public page a customer opens from a link (WhatsApp, website, QR code). */
export default function CustomerCall() {
  const call = useCall("customer");
  const live = call.status === "live" || call.status === "connecting";

  return (
    <div className="flex min-h-full flex-col items-center px-5 py-10">
      <div className="w-full max-w-md">
        <div className="text-center">
          <div className="mx-auto grid h-12 w-12 place-items-center rounded-xl bg-olive font-serif text-[22px] text-white">N</div>
          <div className="eyebrow mt-4">Nestora Homes · Sales line</div>
          <h1 className="mt-1 font-serif text-[34px] font-medium">Talk to Maya</h1>
          <p className="mt-2 text-[14px] text-muted">
            Ask about homes in Gurgaon and Delhi: size, floor, price, amenities. Maya answers from our live inventory.
          </p>
        </div>

        <div className="mt-8 flex flex-col items-center">
          <button
            onClick={live ? call.stop : call.start}
            className={`grid h-24 w-24 place-items-center rounded-full text-white shadow-lg transition ${
              live ? "bg-[#2a2a28] hover:bg-black" : "pulse-ring bg-olive hover:bg-olive-dark"
            }`}
            aria-label={live ? "End call" : "Call Maya"}
          >
            {live ? <PhoneOff className="h-9 w-9" /> : <PhoneCall className="h-9 w-9" />}
          </button>
          <div className="mt-4 flex h-6 items-center gap-2 text-[13.5px] text-muted">
            {call.status === "idle" && "Tap to call Maya"}
            {call.status === "connecting" && "Connecting…"}
            {call.status === "live" && (
              <>
                {call.speaking ? "Maya is speaking" : "Listening…"} <VoiceBars active={call.speaking} />
              </>
            )}
            {call.status === "ended" && "Call ended. Tap to call again."}
            {call.status === "error" && "Could not connect."}
          </div>
        </div>

        {call.error && <div className="mt-4 rounded-lg border border-red-200 bg-red-50 px-4 py-2.5 text-[13px] text-red-700">{call.error}</div>}

        <div className="mt-8 rounded-xl border border-line bg-paper p-4">
          <Transcript turns={call.turns} interim={call.interim} empty="Use headphones for the best experience." />
        </div>
        <p className="mt-6 text-center text-[11.5px] text-muted">Demo project · all listings are fictional.</p>
      </div>
    </div>
  );
}
