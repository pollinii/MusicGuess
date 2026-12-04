const $ = id => document.getElementById(id);

const artists = [
  "The Weeknd", "Dua Lipa", "Taylor Swift",
  "Ed Sheeran", "Ariana Grande", "Imagine Dragons",
  "Billie Eilish", "Bruno Mars", "Coldplay", "Avicii"
];

let track = null;
let score = 0;
let round = 1;
let used = [];

async function findTrack() {
  $("status").textContent = "Ищем музыку...";
  $("message").textContent = "Подожди немного.";
  $("audio").removeAttribute("src");
  $("audio").load();

  track = null;

  try {
    const artist = artists[Math.floor(Math.random() * artists.length)];
    const url = "https://itunes.apple.com/search?term=" +
      encodeURIComponent(artist) + "&entity=song&limit=50";

    const response = await fetch(url, { cache: "no-store" });

    if (!response.ok) throw new Error("Ошибка запроса");

    const data = await response.json();

    const songs = (data.results || []).filter(song =>
      song.previewUrl && song.trackName && song.artistName
    );

    if (!songs.length) {
      throw new Error("Нет доступных музыкальных превью");
    }

    let available = songs.filter(song =>
      !used.includes(song.trackId)
    );

    if (!available.length) {
      used = [];
      available = songs;
    }

    track = available[Math.floor(Math.random() * available.length)];
    used.push(track.trackId);

    $("audio").src = track.previewUrl;
    $("audio").load();

    $("status").textContent = "Музыка найдена!";
    $("hint").textContent = "Нажми ▶ и угадай песню.";
    $("message").textContent = "Фрагмент готов к прослушиванию.";
    $("answer").value = "";

  } catch (error) {
    console.error(error);
    $("status").textContent = "Не удалось загрузить музыку";
    $("message").textContent = error.message;
  }
}

function nextRound() {
  round++;

  if (round > 10) {
    $("status").textContent = "Игра окончена!";
    $("hint").textContent = "Твой результат: " + score + " из 10";
    $("round").textContent = "ИГРА ЗАВЕРШЕНА";
    track = null;
    $("audio").removeAttribute("src");
    $("audio").load();
    return;
  }

  $("round").textContent = "РАУНД " + round + " / 10";
  findTrack();
}

$("guess").onclick = () => {
  if (!track) {
    $("message").textContent = "Сначала найди фрагмент.";
    return;
  }

  const answer = $("answer").value.trim().toLowerCase();

  if (!answer) {
    $("message").textContent = "Введи название или исполнителя.";
    return;
  }

  const title = track.trackName.toLowerCase();
  const artist = track.artistName.toLowerCase();

  if (
    title.includes(answer) ||
    artist.includes(answer) ||
    answer.includes(title) ||
    answer.includes(artist)
  ) {
    score++;
    $("score").textContent = score;
    $("status").textContent = "Правильно! 🎉";
    $("hint").textContent = track.trackName + " — " + track.artistName;
    $("message").textContent = "+1 очко";

    setTimeout(nextRound, 1800);
  } else {
    $("message").textContent = "Неверно. Попробуй ещё!";
  }
};

$("new").onclick = () => {
  if (round > 10) {
    round = 1;
    score = 0;
    used = [];
    $("score").textContent = "0";
    $("round").textContent = "РАУНД 1 / 10";
  }

  findTrack();
};

$("skip").onclick = () => {
  if (!track) return;

  $("hint").textContent =
    "Это была: " + track.trackName + " — " + track.artistName;

  $("message").textContent = "Раунд пропущен.";
  setTimeout(nextRound, 1600);
};

$("answer").addEventListener("keydown", event => {
  if (event.key === "Enter") {
    $("guess").click();
  }
});

findTrack();
