import { createRouter, createWebHashHistory } from "vue-router";

import ConsoleOverview from "../views/ConsoleOverview.vue";

export const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    {
      path: "/",
      name: "overview",
      component: ConsoleOverview,
    },
  ],
});
