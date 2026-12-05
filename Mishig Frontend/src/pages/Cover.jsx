import { useRef } from "react";
import "../professional.css";
import "../dailyfeed.css";

const words = {
  en: { title: "Explore", intro: "A few moments of calm.", more: "More", language: "Language", clips: ["Morning hills", "Quiet water", "Evening sky"] },
  am: { title: "ያስሱ", intro: "ጥቂት የእረፍት ጊዜያት።", more: "ተጨማሪ", language: "ቋንቋ", clips: ["የጠዋት ኮረብታዎች", "ጸጥ ያለ ውሃ", "የምሽት ሰማይ"] },
  om: { title: "Sakatta'i", intro: "Yeroo tasgabbii muraasa.", more: "Dabalata", language: "Afaan", clips: ["Gaarran ganamaa", "Bishaan tasgabbaa'aa", "Samii galgalaa"] }
};

const clips = ["morning.mp4", "water.mp4", "evening.mp4"];

export default function Cover({ language, setLanguage, navigate }) {
  const previousTap = useRef(null);
  const text = words[language] || words.en;

  function openShortcut() {
    const now = performance.now();
    if (previousTap.current !== null && now - previousTap.current <= 1500) {
      previousTap.current = null;
      navigate("home");
    } else {
      previousTap.current = now;
    }
  }

  function pauseOtherVideos(event) {
    const current = event.currentTarget;
    current.closest(".dailyfeed")?.querySelectorAll("video").forEach(video => {
      if (video !== current) video.pause();
    });
  }

  return (
    <div className="dailyfeed">
      <header className="df-header">
        <div className="df-header-inner">
          <div className="df-brand"><span aria-hidden="true">▶</span> DailyFeed</div>
          <div className="df-tools">
            <select aria-label={text.language} value={language} onChange={event => setLanguage(event.target.value)}>
              <option value="en">English</option>
              <option value="am">አማርኛ</option>
              <option value="om">Afaan Oromoo</option>
            </select>
            <button type="button" className="df-more" onClick={openShortcut} aria-label={text.more}>···</button>
          </div>
        </div>
      </header>
      <main className="df-main">
        <div className="df-intro"><h1>{text.title}</h1><p>{text.intro}</p></div>
        <div className="df-grid">
          {clips.map((clip, index) => (
            <article className="df-card" key={clip}>
              <video controls playsInline muted preload="metadata" aria-label={text.clips[index]}
                onPlay={pauseOtherVideos} src={`${import.meta.env.BASE_URL}dailyfeed/${clip}`} />
              <h2>{text.clips[index]}</h2>
            </article>
          ))}
        </div>
      </main>
    </div>
  );
}
