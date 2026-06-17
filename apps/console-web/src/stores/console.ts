import { defineStore } from "pinia";
import { ref } from "vue";

export const useConsoleStore = defineStore("console", () => {
  const selectedCategory = ref("all");

  function selectCategory(category: string): void {
    selectedCategory.value = category;
  }

  return {
    selectedCategory,
    selectCategory,
  };
});
