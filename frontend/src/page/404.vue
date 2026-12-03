<template>
  <div class="min-h-screen flex flex-col items-center justify-center py-12 px-4 relative overflow-hidden bg-retro-bg">
    <div class="relative z-10 text-center flex flex-col items-center gap-6">
      <h1 class="text-5xl md:text-6xl font-bold neon-text">
        404
      </h1>

      <p class="text-xl md:text-2xl font-semibold font-orbitron text-retro-pink">
        Tej strony nie ma na naszej fali
      </p>

      <p class="text-lg text-retro-cyan max-w-md">
        Adres jest błędny albo strona została przeniesiona. Wróć na stronę główną i zaproponuj utwór.
      </p>

      <router-link
        to="/"
        class="retro-button rounded-lg px-6 py-3 shadow-lg flex items-center gap-2"
        style="text-decoration: none;"
      >
        ← Wróć na stronę główną
      </router-link>
    </div>

    <p class="mt-10 relative z-10 text-retro-pink">© Radio Górka</p>
  </div>
</template>
