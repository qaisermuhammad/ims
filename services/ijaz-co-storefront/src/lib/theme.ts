import { createDarkTheme, createLightTheme, type BrandVariants, type Theme } from '@fluentui/react-components';

// Fluent ramps progress from darkest (10) to lightest (160).
const forest: BrandVariants = {
  10: '#071511', 20: '#0d231c', 30: '#133127', 40: '#193c31',
  50: '#1e4539', 60: '#224c40', 70: '#255145', 80: '#28564b',
  90: '#386b5b', 100: '#4e826f', 110: '#689b86', 120: '#8fc9b5',
  130: '#afd9c9', 140: '#cbe7dc', 150: '#e0f0e9', 160: '#f0f8f4',
};

function theme(dark: boolean): Theme {
  return {
    ...(dark ? createDarkTheme(forest) : createLightTheme(forest)),
    fontFamilyBase: 'Inter, system-ui, "Segoe UI", sans-serif',
    borderRadiusSmall: '6px', borderRadiusMedium: '8px',
    borderRadiusLarge: '12px', borderRadiusXLarge: '16px',
    colorNeutralBackground1: dark ? '#1b2522' : '#e9ecdf',
    colorNeutralBackground1Hover: dark ? '#25332d' : '#dce3d4',
    colorNeutralBackground1Pressed: dark ? '#304038' : '#e5ebe3',
    colorNeutralBackground2: dark ? '#131c18' : '#dfe5d8',
    colorNeutralBackground3: dark ? '#25332d' : '#d9e0d1',
    colorNeutralForeground1: dark ? '#e8eee8' : '#25352d',
    colorNeutralForeground2: dark ? '#afbeb3' : '#637168',
    colorNeutralForeground3: dark ? '#afbeb3' : '#637168',
    colorNeutralForeground4: dark ? '#afbeb3' : '#637168',
    colorNeutralStroke1: dark ? '#3b4c42' : '#d8ded5',
    colorNeutralStroke2: dark ? '#34443b' : '#e4e7df',
    colorBrandForeground1: dark ? '#8fc9b5' : '#28564b',
    colorBrandForeground2: dark ? '#afd9c9' : '#224c40',
    colorBrandBackground: dark ? '#8fc9b5' : '#28564b',
    colorBrandBackgroundHover: dark ? '#afd9c9' : '#224c40',
    colorBrandBackgroundPressed: dark ? '#cbe7dc' : '#193c31',
    colorNeutralForegroundOnBrand: dark ? '#131c18' : '#ffffff',
    colorBrandBackground2: dark ? '#253d32' : '#e8f0e9',
    colorCompoundBrandBackground: dark ? '#8fc9b5' : '#28564b',
    colorCompoundBrandBackgroundHover: dark ? '#afd9c9' : '#224c40',
    colorCompoundBrandBackgroundPressed: dark ? '#cbe7dc' : '#193c31',
    colorCompoundBrandForeground1: dark ? '#8fc9b5' : '#28564b',
    colorCompoundBrandForeground1Hover: dark ? '#afd9c9' : '#224c40',
    colorCompoundBrandForeground1Pressed: dark ? '#cbe7dc' : '#193c31',
    colorCompoundBrandStroke: dark ? '#8fc9b5' : '#28564b',
    colorStrokeFocus2: dark ? '#8fc9b5' : '#28564b',
  };
}

export const lightTheme = theme(false);
export const darkTheme = theme(true);
